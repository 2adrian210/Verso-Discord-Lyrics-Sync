"""Offline regression checks. No account files or live Discord calls are used."""

import asyncio
from contextlib import closing
from datetime import datetime, timedelta, timezone
import importlib
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lyric_cache
from lyric_cache import LyricCache, LyricLookup, track_key


LRC = "[00:00.00]First line\n[00:10.00]Second line\n[00:20.00]Third line"
_real_sleep = asyncio.sleep


class CacheTests(unittest.TestCase):
    def test_persistent_normalized_cache_and_ttls(self):
        with tempfile.TemporaryDirectory() as directory:
            now = [1000000000.0]
            cache = LyricCache(directory, clock=lambda: now[0])
            key = track_key("  ＳＯＮＧ  Name ", " ARTIST ")
            self.assertEqual(key, track_key("song name", "artist"))
            self.assertNotEqual(track_key("a b", "c"), track_key("a", "b c"))
            cache.put(key, LRC)
            persisted = LyricCache(directory, clock=lambda: now[0])
            self.assertEqual(persisted.get(key).lrc, LRC)
            self.assertTrue(persisted.get(key).fresh)
            now[0] += lyric_cache.POSITIVE_TTL + 1
            self.assertFalse(persisted.get(key).fresh)
            persisted.put(key, None)  # An offline refresh retains the lyrics.
            self.assertEqual(LyricCache(directory, clock=lambda: now[0]).get(key).lrc, LRC)
            now[0] += lyric_cache.STALE_TTL
            self.assertIsNone(persisted.get(key))

    def test_negative_result_expires_and_invalid_lrc_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            now = [1000000000.0]
            cache = LyricCache(directory, clock=lambda: now[0])
            key = track_key("missing", "artist")
            for invalid in (None, "plain lyrics", "[00:99]Invalid seconds", "[00:00]\ud800", "[00:00]" + "x" * lyric_cache.MAX_LRC_BYTES):
                cache.put(key, invalid)
                self.assertIsNone(cache.get(key).lrc)
            now[0] += lyric_cache.NEGATIVE_TTL + 1
            self.assertIsNone(cache.get(key))

    def test_cache_bounds_and_damaged_database_do_not_break_memory_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(lyric_cache, "MAX_ENTRIES", 2):
                cache = LyricCache(directory)
                for number in range(4):
                    cache.put(track_key(str(number), "artist"), LRC)
                with closing(sqlite3.connect(cache.path)) as db:
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM lyrics").fetchone()[0], 2)
                self.assertLessEqual(len(cache._memory), 2)
            damaged = Path(directory, "damaged")
            damaged.mkdir()
            (damaged / "lyrics-cache.sqlite3").write_bytes(b"invalid SQLite")
            cache = LyricCache(str(damaged))
            key = track_key("song", "artist")
            self.assertIsNone(cache.get(key))
            cache.put(key, LRC)
            self.assertEqual(cache.get(key).lrc, LRC)

    def test_worker_bound_and_only_latest_pending_song_is_searched(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second, release, latest = (threading.Event() for _ in range(4))
            calls = []

            def search(query):
                calls.append(query)
                if query == "one":
                    first.set()
                    release.wait(3)
                elif query == "two":
                    second.set()
                    release.wait(3)
                elif query == "latest":
                    latest.set()
                return LRC

            lookup = LyricLookup(directory, search)
            try:
                lookup.request("one", "one")
                self.assertTrue(first.wait(1))
                lookup.request("two", "two")
                self.assertTrue(second.wait(1))
                lookup.request("skipped", "skipped")
                lookup.request("latest", "latest")
                workers = [thread for thread in threading.enumerate() if thread.name.startswith("Verso-Lyrics-")]
                self.assertEqual(len(workers), 2)
                self.assertTrue(all(thread.daemon for thread in workers))
                release.set()
                self.assertTrue(latest.wait(1))
                self.assertNotIn("skipped", calls)
            finally:
                release.set()
                lookup.close()
                # Let the tiny cache writes finish before removing the folder.
                deadline = time.monotonic() + 1
                while time.monotonic() < deadline:
                    with lyric_cache._WORKERS._condition:
                        active = any(owner is lookup for owner, _ in lyric_cache._WORKERS._active)
                    if not active:
                        break
                    time.sleep(0.005)


class MainLoopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Set both paths and a dummy environment token before import. Importing
        # lyrics therefore cannot read the user's credential file.
        cls.import_directory = tempfile.TemporaryDirectory()
        with patch.dict(os.environ, {"VERSO_DATA_DIR": cls.import_directory.name, "DISCORD_TOKEN": "offline-test-token"}):
            cls.lyrics = importlib.import_module("lyrics")

    @classmethod
    def tearDownClass(cls):
        cls.import_directory.cleanup()

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.lyrics.STOP_EVENT.clear()
        self.addCleanup(self.lyrics.STOP_EVENT.clear)
        self.addCleanup(self.wait_for_workers)

    def wait_for_workers(self):
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            with lyric_cache._WORKERS._condition:
                active = any(owner.cache.path.startswith(self.directory.name) for owner, _ in lyric_cache._WORKERS._active)
            if not active:
                return
            time.sleep(0.005)
        self.fail("Offline test did not release its lyric worker")

    async def run_loop(self, media, search, updates=None, sends=None):
        ticks = [0.0]

        async def fast_sleep(_seconds):
            await _real_sleep(0.01)

        async def next_media():
            ticks[0] += 0.4
            return await media()

        def send(text, emoji=None):
            if sends is not None:
                sends.append(text)
            return True

        with patch.object(self.lyrics, "_app_dir", return_value=self.directory.name), \
             patch.object(self.lyrics, "get_media_info", side_effect=next_media), \
             patch.object(self.lyrics.syncedlyrics, "search", side_effect=search), \
             patch.object(self.lyrics, "update_discord_status", side_effect=send), \
             patch.object(self.lyrics, "discord_status_delay", return_value=0), \
             patch.object(self.lyrics, "INTERACTIVE", False), \
             patch.object(self.lyrics, "PAUSED", False), \
             patch.object(self.lyrics, "time", SimpleNamespace(monotonic=lambda: ticks[0])), \
             patch.object(self.lyrics.asyncio, "sleep", side_effect=fast_sleep):
            await self.lyrics.main_loop(1, on_update=(lambda info, line: updates.append((info, line))) if updates is not None else None,
                                        options_provider=lambda: {"instrumentalEnabled": False})

    def test_persistent_cache_works_offline_and_seek_updates_without_search(self):
        cache = LyricCache(self.directory.name)
        cache.put(track_key("Song", "Artist"), LRC)
        positions = iter([15, 25, 5, 5])
        count = [0]
        updates = []

        async def media():
            count[0] += 1
            position = next(positions)
            if count[0] == 4:
                self.lyrics.STOP_EVENT.set()
            return {"title": "Song", "artist": "Artist", "position": position, "status": self.lyrics.PlaybackStatus.PLAYING}

        search = unittest.mock.Mock(side_effect=AssertionError("A cached song must not hit the network"))
        asyncio.run(self.run_loop(media, search, updates))
        self.assertEqual([line for _info, line in updates[:3]], ["Second line", "Third line", "First line"])
        search.assert_not_called()

    def test_old_search_cannot_replace_new_song_lyrics_metadata_or_status(self):
        old_started, release_old, old_finished = (threading.Event() for _ in range(3))
        updates, sends, calls = [], [], []
        count = [0]

        def search(query):
            calls.append(query)
            if query == "Old Artist":
                old_started.set()
                release_old.wait(3)
                old_finished.set()
                return "[00:00.00]Obsolete lyric"
            return "[00:00.00]Current lyric"

        async def media():
            count[0] += 1
            title = "Old" if count[0] == 1 else "New"
            if count[0] >= 8:
                release_old.set()
            if count[0] >= 24:
                self.lyrics.STOP_EVENT.set()
            return {"title": title, "artist": "Artist", "position": count[0], "status": self.lyrics.PlaybackStatus.PLAYING}

        try:
            asyncio.run(self.run_loop(media, search, updates, sends))
            self.assertTrue(old_started.is_set())
            self.assertTrue(old_finished.is_set())
            self.assertIn("New Artist", calls)
            self.assertTrue(any(line == "Current lyric" for info, line in updates if info["title"] == "New"))
            self.assertTrue(all(line != "Obsolete lyric" for info, line in updates if info["title"] == "New"))
            self.assertNotIn("Obsolete lyric", sends)
            self.assertIn("Current lyric", sends)
            self.assertTrue(all(info["title"] == "New" for info, _line in updates[1:]))
        finally:
            release_old.set()

    def test_expired_cache_stays_visible_when_refresh_is_offline(self):
        cache = LyricCache(self.directory.name, clock=lambda: time.time() - lyric_cache.POSITIVE_TTL - 10)
        cache.put(track_key("Song", "Artist"), LRC)
        count = [0]
        updates = []

        async def media():
            count[0] += 1
            if count[0] == 12:
                self.lyrics.STOP_EVENT.set()
            return {"title": "Song", "artist": "Artist", "position": 15, "status": self.lyrics.PlaybackStatus.PLAYING}

        search = unittest.mock.Mock(side_effect=OSError("offline"))
        asyncio.run(self.run_loop(media, search, updates))
        self.assertTrue(all(line == "Second line" for _info, line in updates))
        search.assert_called_once()
        self.assertEqual(LyricCache(self.directory.name).get(track_key("Song", "Artist")).lrc, LRC)

    def test_shutdown_does_not_wait_for_a_slow_search(self):
        started, release = threading.Event(), threading.Event()
        count = [0]

        def search(_query):
            started.set()
            release.wait(3)
            return LRC

        async def media():
            count[0] += 1
            if count[0] == 6:
                self.lyrics.STOP_EVENT.set()
            return {"title": "Slow", "artist": "Artist", "position": 5, "status": self.lyrics.PlaybackStatus.PLAYING}

        start = time.monotonic()
        try:
            asyncio.run(self.run_loop(media, search))
            self.assertTrue(started.is_set())
            self.assertLess(time.monotonic() - start, 1)
            self.assertFalse(release.is_set())
        finally:
            release.set()

    def test_get_media_info_with_a_fake_media_manager(self):
        class Session:
            def get_playback_info(inner):
                return SimpleNamespace(playback_status=self.lyrics.PlaybackStatus.PLAYING)

            async def try_get_media_properties_async(inner):
                return SimpleNamespace(title="Fake title", artist="Fake artist")

            def get_timeline_properties(inner):
                return SimpleNamespace(position=timedelta(seconds=12), last_updated_time=datetime.now(timezone.utc))

        class Manager:
            @staticmethod
            async def request_async():
                return SimpleNamespace(get_current_session=lambda: Session())

        with patch.object(self.lyrics, "MediaManager", Manager):
            info = asyncio.run(self.lyrics.get_media_info())
        self.assertEqual((info["title"], info["artist"]), ("Fake title", "Fake artist"))
        self.assertAlmostEqual(info["position"], 12, delta=0.1)


if __name__ == "__main__":
    unittest.main()
