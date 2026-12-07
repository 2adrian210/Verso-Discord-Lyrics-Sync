"""Bounded persistent LRC cache and non-blocking, latest-track lyric lookup.

The lookup workers are daemons rather than asyncio's default executor: a slow
provider must never keep asyncio.run() (and application shutdown) waiting.
Only two searches can run in this process; a single pending slot follows the
latest track instead of downloading a backlog of skipped songs.
"""

from dataclasses import dataclass
from contextlib import contextmanager
import hashlib
import json
import math
import os
import re
import sqlite3
import threading
import time
import unicodedata


POSITIVE_TTL = 30 * 24 * 60 * 60
STALE_TTL = 180 * 24 * 60 * 60
NEGATIVE_TTL = 5 * 60
MAX_LRC_BYTES = 256 * 1024
MAX_ENTRIES = 500
MAX_CACHE_BYTES = 16 * 1024 * 1024
_TIMESTAMP = re.compile(r"^\[(\d{1,4}):(\d{1,2}(?:\.\d{1,3})?)\]\s*(.*)$")


def track_key(title, artist):
    """Keep title and artist distinct; normalize Unicode, spaces and casing."""
    def normalized(value):
        return " ".join(unicodedata.normalize("NFKC", str(value or "")).casefold().split())
    identity = json.dumps([normalized(title), normalized(artist)], ensure_ascii=False)
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def valid_lrc(value):
    """Reject plaintext, malformed timestamps and unexpectedly large responses."""
    if not isinstance(value, str) or not value or "\x00" in value:
        return False
    if len(value) > MAX_LRC_BYTES:
        return False
    try:
        if len(value.encode("utf-8")) > MAX_LRC_BYTES:
            return False
    except UnicodeError:
        return False
    lines = value.splitlines()
    if len(lines) > 8000:
        return False
    usable = False
    for line in lines:
        match = _TIMESTAMP.match(line)
        if match:
            minutes, seconds = int(match[1]), float(match[2])
            if minutes >= 24 * 60 or seconds >= 60:
                return False
            usable = usable or bool(match[3].strip())
    return usable


@dataclass(frozen=True)
class CachedLyrics:
    # None represents a cached negative result; a missing row is Python None.
    lrc: str | None
    fresh: bool


class LyricCache:
    """SQLite failures degrade to an in-memory cache, never stop playback.

    Positive entries are fresh for 30 days and usable offline for 180 days.
    Missing/invalid results suppress retries for only five minutes. Bounds are
    enforced on writes; neither a response nor a damaged database is trusted.
    """

    def __init__(self, directory, clock=time.time):
        self.path = os.path.join(directory, "lyrics-cache.sqlite3")
        self._clock = clock
        self._lock = threading.Lock()
        self._memory = {}
        try:
            os.makedirs(directory, exist_ok=True)
            with self._connect() as db:
                db.execute("CREATE TABLE IF NOT EXISTS lyrics ("
                           "track_key TEXT PRIMARY KEY, lrc TEXT, fetched REAL NOT NULL, "
                           "accessed REAL NOT NULL, size INTEGER NOT NULL)")
        except (OSError, sqlite3.Error):
            pass

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=0.1)
        try:
            with db:
                yield db
        finally:
            db.close()

    def get(self, key):
        now = self._clock()
        with self._lock:
            row = self._memory.get(key)
            if row is None:
                try:
                    with self._connect() as db:
                        row = db.execute("SELECT lrc, fetched FROM lyrics WHERE track_key = ?", (key,)).fetchone()
                        if row is not None:
                            db.execute("UPDATE lyrics SET accessed = ? WHERE track_key = ?", (now, key))
                except (OSError, sqlite3.Error):
                    return None
            if row is None:
                return None
            lrc, fetched = row
            try:
                age = now - float(fetched)
                if not math.isfinite(age) or age < -300:
                    return None
            except (TypeError, ValueError, OverflowError):
                return None
            age = max(0, age)
            if lrc is None:
                return CachedLyrics(None, True) if age < NEGATIVE_TTL else None
            if age >= STALE_TTL or not valid_lrc(lrc):
                return None
            return CachedLyrics(lrc, age < POSITIVE_TTL)

    def put(self, key, lrc):
        lrc = lrc if valid_lrc(lrc) else None
        now = self._clock()
        size = len(lrc.encode("utf-8")) if lrc else 0
        with self._lock:
            # A failed refresh must retain the old offline copy. It remains
            # usable and its retry gets a short in-memory negative cooldown.
            if lrc is None:
                old = self._memory.get(key)
                if old is None:
                    try:
                        with self._connect() as db:
                            old = db.execute("SELECT lrc, fetched FROM lyrics WHERE track_key = ?", (key,)).fetchone()
                    except (OSError, sqlite3.Error):
                        pass
                if old and valid_lrc(old[0]):
                    self._remember(key, old[0], old[1])
                    return
            self._remember(key, lrc, now)
            try:
                with self._connect() as db:
                    db.execute("INSERT OR REPLACE INTO lyrics VALUES (?, ?, ?, ?, ?)", (key, lrc, now, now, size))
                    db.execute("DELETE FROM lyrics WHERE fetched < ? OR (lrc IS NULL AND fetched < ?)",
                               (now - STALE_TTL, now - NEGATIVE_TTL))
                    rows = db.execute("SELECT track_key, size FROM lyrics ORDER BY accessed DESC").fetchall()
                    total = 0
                    for index, (old_key, old_size) in enumerate(rows):
                        total += max(0, int(old_size))
                        if index >= MAX_ENTRIES or total > MAX_CACHE_BYTES:
                            db.execute("DELETE FROM lyrics WHERE track_key = ?", (old_key,))
            except (OSError, sqlite3.Error, TypeError, ValueError, OverflowError):
                pass

    def _remember(self, key, lrc, fetched):
        self._memory.pop(key, None)
        self._memory[key] = (lrc, fetched)
        total = sum(len(row[0].encode("utf-8")) for row in self._memory.values() if row[0])
        while len(self._memory) > MAX_ENTRIES or total > MAX_CACHE_BYTES:
            oldest = next(iter(self._memory))
            value, _ = self._memory.pop(oldest)
            total -= len(value.encode("utf-8")) if value else 0


class _SearchWorkers:
    """Process-wide bound, including when synchronization is stopped/restarted."""

    def __init__(self):
        self._condition = threading.Condition()
        self._pending = None
        self._active = set()
        self._started = False

    def submit(self, owner, key, query):
        with self._condition:
            if owner.closed:
                return False
            if (owner, key) in self._active:
                return True
            self._pending = (owner, key, query)
            if not self._started:
                self._started = True
                for number in range(2):
                    threading.Thread(target=self._run, name=f"Verso-Lyrics-{number + 1}", daemon=True).start()
            self._condition.notify()
            return True

    def discard(self, owner):
        with self._condition:
            if self._pending is not None and self._pending[0] is owner:
                self._pending = None

    def _run(self):
        while True:
            with self._condition:
                while self._pending is None:
                    self._condition.wait()
                owner, key, query = self._pending
                self._pending = None
                self._active.add((owner, key))
            try:
                try:
                    # syncedlyrics has no search timeout argument. Its installed
                    # providers use HTTP timeouts (2s connect, 10s read). Keep it
                    # out of the executor even if a third-party provider stalls.
                    lrc = owner.search(query)
                except Exception:
                    lrc = None
                lrc = lrc if valid_lrc(lrc) else None
                try:
                    owner.cache.put(key, lrc)
                except Exception:
                    # Cache persistence is optional; never lose a worker (or
                    # a valid current result) to an unexpected disk failure.
                    pass
                owner._complete(key, lrc)
            finally:
                with self._condition:
                    self._active.discard((owner, key))


_WORKERS = _SearchWorkers()


class LyricLookup:
    """The media loop reads the cache immediately, then polls completed work."""

    def __init__(self, directory, search):
        self.cache = LyricCache(directory)
        self.search = search
        self.closed = False
        self._lock = threading.Lock()
        self._completed = {}
        self._retry_after = {}

    def request(self, key, query):
        with self._lock:
            retry_after = self._retry_after.get(key, 0)
        if time.monotonic() >= retry_after:
            return _WORKERS.submit(self, key, query)
        return False

    def _complete(self, key, lrc):
        with self._lock:
            if not self.closed:
                if lrc is None:
                    self._retry_after[key] = time.monotonic() + NEGATIVE_TTL
                    while len(self._retry_after) > MAX_ENTRIES:
                        self._retry_after.pop(next(iter(self._retry_after)))
                self._completed[key] = CachedLyrics(lrc, True)
                # Only the current track can be applied. The persistent cache
                # already holds older results, so the mailbox stays bounded.
                while len(self._completed) > 32:
                    self._completed.pop(next(iter(self._completed)))

    def poll(self, key):
        with self._lock:
            return self._completed.pop(key, None)

    def cancel_pending(self):
        """A cache hit on the new track must also drop a skipped queued track."""
        _WORKERS.discard(self)

    def close(self):
        with self._lock:
            self.closed = True
            self._completed.clear()
        _WORKERS.discard(self)
