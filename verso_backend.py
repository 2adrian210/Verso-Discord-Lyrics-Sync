"""Qt Quick bridge. Account secrets stay in Python and Windows DPAPI storage."""
from __future__ import annotations

import asyncio
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import queue
import sys
import threading
import time
from datetime import datetime, timezone

import requests
from PySide6.QtCore import QObject, Property, QThread, QTimer, QUrl, Signal, Slot, Qt
from PySide6.QtGui import QImage, QImageReader
from PySide6.QtWidgets import QFileDialog

import lyrics
from account_store import AccountStore

APP_DIR = Path(lyrics._app_dir())
SETTINGS_FILE = APP_DIR / "ui-settings.json"
ACCOUNTS_FILE = APP_DIR / "accounts.json"
DEFAULTS = {
    "lyricsDelayMs": 0, "themeMode": "auto", "emojiEnabled": True,
    "selectedEmoji": {"id": "", "name": "🎵", "animated": False},
    "idleEnabled": False, "idleText": "Pausado.", "instrumentalEnabled": True,
    "instrumentalText": "{title} — {artist}", "liquidGlassEnabled": True, "clockGlassEnabled": True,
    "waveIntensity": 100, "stretchIntensity": 100, "reflectionIntensity": 100, "lightweightMode": False,
    "skipStartupCredits": False,
}
UNICODE_EMOJIS = [{"id": "", "name": emoji, "animated": False, "url": "", "server": "Unicode"}
                  for emoji in ("🎵", "🎶", "🎧", "🎼", "💿", "✨", "🤍", "🔊")]


def _startup_path():
    if sys.platform == "linux":
        from linux_desktop import startup_path
        return startup_path()
    return Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/Startup/DiscordLyricsStatus.vbs"


class _SyncWorker(QThread):
    update = Signal(object, object)
    failed = Signal(str)

    def __init__(self, preview, interval, options_provider=None, parent=None):
        super().__init__(parent)
        self.preview, self.interval, self.options_provider = preview, interval, options_provider
        self._loop = self._task = None

    def request_stop(self):
        lyrics.STOP_EVENT.set()
        self.requestInterruption()
        loop, task = self._loop, self._task
        if loop is not None and task is not None:
            try:
                loop.call_soon_threadsafe(task.cancel)
            except RuntimeError:
                pass  # The event loop may have just finished naturally.

    def run(self):
        if self.isInterruptionRequested():
            return
        lyrics.PREVIEW = self.preview
        lyrics.PAUSED = False
        lyrics.STOP_EVENT.clear()

        async def sync():
            self._loop, self._task = asyncio.get_running_loop(), asyncio.current_task()
            if self.isInterruptionRequested():
                lyrics.STOP_EVENT.set()
                return
            await lyrics.main_loop(self.interval, on_update=self.update.emit,
                                   options_provider=self.options_provider)

        try:
            asyncio.run(sync())
        except asyncio.CancelledError:
            pass
        except Exception:
            self.failed.emit("Não foi possível continuar a sincronização. Tente novamente.")
        finally:
            self._loop = self._task = None


class _MediaWorker(QThread):
    update = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop = threading.Event()
        self._commands = queue.SimpleQueue()
        self._artwork_key = ""
        self._artwork_url = ""

    def stop(self):
        self._stop.set()

    def command(self, method):
        self._commands.put(method)

    async def _observe(self):
        manager = None
        while not self._stop.is_set():
            result = {}
            try:
                if manager is None:
                    manager = await lyrics.MediaManager.request_async()
                session = manager.get_current_session()
                if session:
                    while not self._commands.empty():
                        method = self._commands.get_nowait()
                        await getattr(session, method)()
                    props = await session.try_get_media_properties_async()
                    playback = session.get_playback_info()
                    timeline = session.get_timeline_properties()
                    playing = playback.playback_status == lyrics.PlaybackStatus.PLAYING
                    position = timeline.position.total_seconds()
                    if playing:
                        position += max(0, (datetime.now(timezone.utc) - timeline.last_updated_time).total_seconds())
                    duration = max(0, (timeline.end_time - timeline.start_time).total_seconds())
                    if sys.platform == "linux":
                        self._artwork_url = props.artwork
                    artwork_key = f"{props.title}|{props.artist}"
                    if artwork_key != self._artwork_key:
                        self._artwork_key = artwork_key
                        if sys.platform != "linux":
                            self._artwork_url = ""
                        try:
                            if props.thumbnail:
                                from winrt.windows.storage.streams import Buffer, InputStreamOptions
                                stream = await props.thumbnail.open_read_async()
                                size = int(stream.size)
                                if 0 < size <= 8 * 1024 * 1024:
                                    buffer = await stream.read_async(Buffer(size), size, InputStreamOptions.NONE)
                                    cache = APP_DIR / "artwork"
                                    cache.mkdir(parents=True, exist_ok=True)
                                    image = cache / (hashlib.sha256(artwork_key.encode()).hexdigest()[:20] + ".jpg")
                                    image.write_bytes(bytes(buffer))
                                    self._artwork_url = QUrl.fromLocalFile(str(image)).toString()
                        except Exception:
                            pass
                    result = {"title": props.title or "", "artist": props.artist or "", "playing": playing,
                              "position": min(position, duration) if duration else max(0, position), "duration": duration,
                              "artwork": self._artwork_url}
                else:
                    while not self._commands.empty():
                        self._commands.get_nowait()
            except Exception:
                pass
            self.update.emit(result)
            for _ in range(8):
                if self._stop.is_set():
                    break
                await asyncio.sleep(.1)

    def run(self):
        asyncio.run(self._observe())


class _ProfileWorker(QThread):
    result = Signal(object)

    def __init__(self, token, parent=None):
        super().__init__(parent)
        self._token = token

    def _cache_avatar(self, user_id, avatar_url, key, extension):
        """Fetch public CDN media once, without sending the account authorization header."""
        limit = 20 * 1024 * 1024
        safe_key = str(key)
        if not safe_key or not all(char.isalnum() or char == "_" for char in safe_key):
            safe_key = hashlib.sha256(avatar_url.encode("utf-8")).hexdigest()[:24]
        cache = APP_DIR / "avatars"
        image = cache / f"{user_id}_{safe_key}.{extension}"
        temporary = cache / f".{image.name}.{id(self)}.part"
        try:
            if image.is_file() and 0 < image.stat().st_size <= limit and QImageReader(str(image)).canRead():
                return QUrl.fromLocalFile(str(image)).toString()
            cache.mkdir(parents=True, exist_ok=True)
            deadline = time.monotonic() + 8
            # A separate unauthenticated request: never use the profile session/token for CDN downloads.
            with requests.get(avatar_url, stream=True, timeout=(3, 4)) as response:
                if response.status_code != 200:
                    return avatar_url
                declared_size = response.headers.get("Content-Length", "")
                if declared_size.isdigit() and int(declared_size) > limit:
                    return avatar_url
                size = 0
                with temporary.open("wb") as output:
                    for chunk in response.iter_content(chunk_size=65536):
                        if self.isInterruptionRequested() or time.monotonic() > deadline:
                            return avatar_url
                        if not chunk:
                            continue
                        size += len(chunk)
                        if size > limit:
                            return avatar_url
                        output.write(chunk)
                if not size or not QImageReader(str(temporary)).canRead():
                    return avatar_url
            os.replace(temporary, image)
            return QUrl.fromLocalFile(str(image)).toString()
        except (OSError, requests.RequestException, ValueError, TypeError):
            return avatar_url
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass

    @staticmethod
    def _is_apng(path):
        """Look for the APNG animation-control chunk before any image data."""
        try:
            with path.open("rb") as source:
                if source.read(8) != b"\x89PNG\r\n\x1a\n":
                    return False
                length = path.stat().st_size
                while header := source.read(8):
                    if len(header) != 8:
                        break
                    size, kind = int.from_bytes(header[:4], "big"), header[4:]
                    if source.tell() + size + 4 > length:
                        break
                    if kind == b"acTL":
                        return size == 8
                    if kind in (b"IDAT", b"IEND"):
                        break
                    source.seek(size + 4, os.SEEK_CUR)
        except OSError:
            pass
        return False

    def _cache_decoration(self, user_id, url, asset):
        """Keep transparent decoration animation in a format Qt can play offline."""
        cache = APP_DIR / "avatars"
        animated = cache / f"{user_id}_decoration_{asset}.webp"
        temporary = cache / f".{animated.name}.{id(self)}.part"
        frames = []
        limit = 20 * 1024 * 1024
        try:
            reader = QImageReader(str(animated))
            if (animated.is_file() and 0 < animated.stat().st_size <= limit
                    and reader.canRead() and reader.supportsAnimation()):
                return QUrl.fromLocalFile(str(animated)).toString()
        except OSError:
            pass
        original = self._cache_avatar(user_id, url, f"decoration_{asset}", "png")
        source_url = QUrl(original)
        if not source_url.isLocalFile():
            return original
        source = Path(source_url.toLocalFile())
        if QImageReader(str(source)).supportsAnimation() or not self._is_apng(source):
            return original
        try:
            from PIL import Image

            durations, elapsed, previous_end = [], 0.0, 0
            deadline = time.monotonic() + 8
            with Image.open(source) as image:
                start = 1 if image.info.get("default_image", False) else 0
                count = getattr(image, "n_frames", 1) - start
                if not 1 < count <= 512 or image.width * image.height * count > 32_000_000:
                    return original
                loop = int(image.info.get("loop", 0))
                for index in range(start, start + count):
                    if self.isInterruptionRequested() or time.monotonic() > deadline:
                        return original
                    image.seek(index)
                    frames.append(image.convert("RGBA"))
                    elapsed += max(0.0, float(image.info.get("duration", 100)))
                    end = round(elapsed)
                    durations.append(end - previous_end)
                    previous_end = end
            frames[0].save(temporary, format="WEBP", save_all=True, append_images=frames[1:],
                           lossless=True, exact=True, method=3, duration=durations, loop=loop)
            reader = QImageReader(str(temporary))
            usable = (not self.isInterruptionRequested() and 0 < temporary.stat().st_size <= limit
                      and reader.canRead() and reader.supportsAnimation())
            # Release the decoder's file handle before replacing the file on Windows.
            del reader
            if not usable:
                return original
            os.replace(temporary, animated)
            return QUrl.fromLocalFile(str(animated)).toString()
        except Exception:
            # The original PNG remains usable if Pillow/WebP is unavailable or conversion fails.
            return original
        finally:
            for frame in frames:
                frame.close()
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass

    def run(self):
        result = {"valid": False, "error": "Não foi possível conectar ao Discord."}
        try:
            response = requests.get("https://discord.com/api/v10/users/@me",
                                    headers={"Authorization": self._token}, timeout=(4, 8))
            if response.status_code == 200:
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError("Invalid profile")
                user_id = str(data.get("id", ""))
                if not user_id.isdigit():
                    raise ValueError("Invalid profile")
                avatar = data.get("avatar")
                if avatar:
                    extension = "gif" if str(avatar).startswith("a_") else "png"
                    avatar_url = f"https://cdn.discordapp.com/avatars/{user_id}/{avatar}.{extension}?size=1024"
                    cache_key = str(avatar)
                else:
                    discriminator = str(data.get("discriminator", "0"))
                    index = int(discriminator) % 5 if discriminator.isdigit() and discriminator != "0" else (int(user_id) >> 22) % 6
                    avatar_url = f"https://cdn.discordapp.com/embed/avatars/{index}.png"
                    extension, cache_key = "png", f"default_{index}"
                local_avatar = self._cache_avatar(user_id, avatar_url, cache_key, extension)
                decoration_data = data.get("avatar_decoration_data")
                decoration_asset = decoration_data.get("asset", "") if isinstance(decoration_data, dict) else ""
                if (not isinstance(decoration_asset, str) or len(decoration_asset) > 128
                        or not decoration_asset.isascii()
                        or not decoration_asset.replace("_", "").isalnum()):
                    decoration_asset = ""
                decoration_url = (f"https://cdn.discordapp.com/avatar-decoration-presets/{decoration_asset}.png"
                                  "?size=1024&passthrough=true") if decoration_asset else ""
                local_decoration = (self._cache_decoration(user_id, decoration_url, decoration_asset)
                                    if decoration_url else "")
                result = {"id": user_id, "name": data.get("global_name") or data.get("username") or "Conta",
                          "avatar": local_avatar, "avatarRemote": avatar_url,
                          "avatarDecoration": local_decoration, "avatarDecorationRemote": decoration_url,
                          "avatarDecorationAsset": decoration_asset, "valid": True}
            elif response.status_code == 401:
                result["error"] = "Token inválido. Confira e tente novamente."
                result["invalid"] = True
            elif response.status_code == 429:
                result["error"] = "O Discord limitou a conexão. Aguarde e tente novamente."
        except (requests.RequestException, ValueError, TypeError):
            pass
        finally:
            self._token = ""
        if not self.isInterruptionRequested():
            self.result.emit(result)


class _EmojiWorker(QThread):
    result = Signal(object)

    def __init__(self, token, parent=None):
        super().__init__(parent)
        self._token = token

    def run(self):
        items, seen, error = [], set(), ""
        try:
            with requests.Session() as session:
                session.headers.update({"Authorization": self._token})
                response = session.get("https://discord.com/api/v10/users/@me/guilds", params={"limit": 100}, timeout=(4, 8))
                if response.status_code == 429:
                    error = "O Discord limitou a busca. Tente novamente mais tarde."
                elif response.status_code != 200:
                    error = "Não foi possível buscar os emojis desta conta."
                else:
                    guilds = response.json()
                    if not isinstance(guilds, list):
                        raise ValueError("Invalid guild response")
                    failures = 0
                    for guild in guilds[:100]:
                        if self.isInterruptionRequested() or len(items) >= 3000:
                            break
                        guild_id = str(guild.get("id", ""))
                        if not guild_id.isdigit():
                            continue
                        try:
                            response = session.get(f"https://discord.com/api/v10/guilds/{guild_id}/emojis", timeout=(3, 5))
                        except requests.RequestException:
                            failures += 1
                            if failures >= 2:
                                error = "A busca foi interrompida por falha de conexão."
                                break
                            continue
                        if response.status_code == 429:
                            error = "O Discord limitou a busca. Alguns emojis ainda não foram carregados."
                            break
                        if response.status_code != 200:
                            continue
                        failures = 0
                        rows = response.json()
                        if not isinstance(rows, list):
                            continue
                        for row in rows:
                            emoji_id = str(row.get("id", ""))
                            if not emoji_id.isdigit() or emoji_id in seen or row.get("available") is False:
                                continue
                            seen.add(emoji_id)
                            animated = bool(row.get("animated", False))
                            extension = "gif" if animated else "png"
                            items.append({"id": emoji_id, "name": row.get("name") or "emoji", "animated": animated,
                                          "url": f"https://cdn.discordapp.com/emojis/{emoji_id}.{extension}?size=64",
                                          "server": str(guild.get("name", ""))})
                        self.msleep(80)
        except (requests.RequestException, ValueError, TypeError):
            error = "Não foi possível buscar os emojis desta conta."
        finally:
            self._token = ""
        if not self.isInterruptionRequested():
            self.result.emit({"items": items, "error": error})


class Backend(QObject):
    mediaChanged = Signal()
    stateChanged = Signal()
    profileChanged = Signal()
    settingsChanged = Signal()
    toast = Signal(str)

    @Slot(result=bool)
    def primaryPointerPressed(self):
        # Native system-move loops don't always deliver a mouse release to QML.
        if os.name == "nt":
            return bool(ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000)
        from PySide6.QtGui import QGuiApplication
        return bool(QGuiApplication.mouseButtons() & Qt.LeftButton)

    def __init__(self, parent=None, default_wallpaper=None):
        super().__init__(parent)
        try:
            self._settings = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if not isinstance(self._settings, dict):
                self._settings = {}
        except (OSError, ValueError):
            self._settings = {}
        for key, value in DEFAULTS.items():
            self._settings.setdefault(key, dict(value) if isinstance(value, dict) else value)
        self._default_wallpaper = str(default_wallpaper or APP_DIR / "assets/wallpaper.jpg")
        self._auto_theme = "dark"
        self._compute_auto_theme()
        self._title, self._artist, self._lyric = "Nenhuma música", "Abra o Spotify ou outro app de música", "Aguardando reprodução."
        self._position = self._duration = 0.0
        self._playing = self._running = self._preview = False
        self._artwork_url = ""
        self._profile_name, self._remote_avatar = "Conta", ""
        self._sync = None
        self._profile_workers, self._emoji_workers = [], []
        self._account_busy = self._emoji_loading = self._profile_valid = self._closing = False
        self._request_serial = 0
        self._emoji_serial = 0
        self._store = AccountStore(ACCOUNTS_FILE)
        self._active_id = ""
        self._available_emojis = list(UNICODE_EMOJIS)
        self._interval = lyrics.load_interval()
        try:
            stored_token = self._store.token(self._store.active) if self._store.active else ""
            if stored_token and not lyrics.DISCORD_TOKEN:
                lyrics.DISCORD_TOKEN = stored_token
                lyrics.save_token(stored_token)
            if stored_token and stored_token == lyrics.DISCORD_TOKEN:
                self._use_cached_profile(self._store.active)
        except (OSError, ValueError, KeyError):
            pass
        self._monitor = _MediaWorker(self)
        self._monitor.update.connect(self._media_update)
        self._monitor.start()
        QTimer.singleShot(700, self.refreshProfile)

    @Property(str, notify=mediaChanged)
    def title(self): return self._title

    @Property(str, notify=mediaChanged)
    def artist(self): return self._artist

    @Property(str, notify=mediaChanged)
    def lyric(self): return self._lyric

    @Property(float, notify=mediaChanged)
    def position(self): return self._position

    @Property(float, notify=mediaChanged)
    def duration(self): return self._duration

    @Property(bool, notify=mediaChanged)
    def playing(self): return self._playing

    @Property(str, notify=mediaChanged)
    def artworkUrl(self): return self._artwork_url

    @Property(bool, notify=stateChanged)
    def running(self): return self._running

    @Property(bool, notify=stateChanged)
    def preview(self): return self._preview

    @Property(bool, notify=profileChanged)
    def tokenConfigured(self): return bool(lyrics.DISCORD_TOKEN)

    @Property(bool, notify=profileChanged)
    def profileValid(self): return self._profile_valid

    @Property(bool, notify=profileChanged)
    def accountBusy(self): return self._account_busy

    @Property(str, notify=profileChanged)
    def activeAccountId(self): return self._active_id

    @Property("QVariantList", notify=profileChanged)
    def accounts(self): return self._store.public_accounts(self._active_id)

    @Property(str, notify=profileChanged)
    def profileName(self): return self._profile_name

    @Property(str, notify=profileChanged)
    def avatarUrl(self):
        record = self._store.records.get(self._active_id, {})
        return record.get("avatarOverride") or self._remote_avatar

    @Property(str, notify=profileChanged)
    def avatarDecorationUrl(self):
        return self._store.records.get(self._active_id, {}).get("avatarDecoration", "")

    @Property("QVariantList", notify=profileChanged)
    def availableEmojis(self): return self._available_emojis

    @Property(bool, notify=profileChanged)
    def emojiLoading(self): return self._emoji_loading

    @Property(str, notify=settingsChanged)
    def wallpaperUrl(self):
        return self._settings.get("wallpaper", "") or QUrl.fromLocalFile(self._default_wallpaper).toString()

    @Property(float, notify=settingsChanged)
    def interval(self): return self._interval

    @Property(bool, notify=settingsChanged)
    def autostart(self): return _startup_path().exists()

    @Property(bool, notify=settingsChanged)
    def skipStartupCredits(self): return self._settings.get("skipStartupCredits", False) is True

    @Property(bool, notify=settingsChanged)
    def liquidGlassEnabled(self): return bool(self._settings.get("liquidGlassEnabled", True))

    @Property(bool, notify=settingsChanged)
    def clockGlassEnabled(self): return bool(self._settings.get("clockGlassEnabled", True))

    def _effect_intensity(self, key):
        try:
            return max(0, min(150, int(self._settings.get(key, 100))))
        except (TypeError, ValueError, OverflowError):
            return 100

    @Property(int, notify=settingsChanged)
    def waveIntensity(self): return self._effect_intensity("waveIntensity")

    @Property(int, notify=settingsChanged)
    def stretchIntensity(self): return self._effect_intensity("stretchIntensity")

    @Property(int, notify=settingsChanged)
    def reflectionIntensity(self): return self._effect_intensity("reflectionIntensity")

    @Property(bool, notify=settingsChanged)
    def lightweightMode(self): return bool(self._settings.get("lightweightMode", False))

    @Property(int, notify=settingsChanged)
    def lyricsDelayMs(self): return max(-5000, min(5000, int(self._settings.get("lyricsDelayMs", 0))))

    @Property(str, notify=settingsChanged)
    def themeMode(self):
        mode = self._settings.get("textThemeMode")
        if mode in ("auto", "light", "dark"):
            return mode
        # Preserve the former text colour while separating it from the old wallpaper filter.
        return {"light": "dark", "dark": "light"}.get(self._settings.get("themeMode"), "auto")

    @Property(str, notify=settingsChanged)
    def effectiveTheme(self):
        if self.themeMode == "auto":
            return "dark" if self._auto_theme == "light" else "light"
        return self.themeMode

    def _emoji_preferences(self):
        return self._settings.get("emojiByAccount", {}).get(self._active_id, {}) if self._active_id else {}

    def _sync_active_emoji_settings(self):
        """Keep the standalone/hidden engine's flat preferences aligned with the selected account."""
        rows = dict(self._settings.get("emojiByAccount", {}))
        if self._active_id:
            row = rows.get(self._active_id)
            if row is None:
                # Migrate pre-account preferences once; new accounts then begin with neutral defaults.
                source = self._settings if not rows else DEFAULTS
                row = {"enabled": bool(source.get("emojiEnabled", True)),
                       "selected": dict(source.get("selectedEmoji", DEFAULTS["selectedEmoji"]))}
                rows[self._active_id] = row
                self._settings["emojiByAccount"] = rows
            enabled, selected = bool(row.get("enabled", True)), dict(row.get("selected", DEFAULTS["selectedEmoji"]))
        else:
            enabled, selected = True, dict(DEFAULTS["selectedEmoji"])
        self._settings["emojiEnabled"] = enabled
        self._settings["selectedEmoji"] = selected
        self._save_settings()

    @Property(bool, notify=settingsChanged)
    def emojiEnabled(self): return bool(self._emoji_preferences().get("enabled", self._settings.get("emojiEnabled", True)))

    @Property("QVariantMap", notify=settingsChanged)
    def selectedEmoji(self):
        return dict(self._emoji_preferences().get("selected", self._settings.get("selectedEmoji", DEFAULTS["selectedEmoji"])))

    @Property(bool, notify=settingsChanged)
    def idleEnabled(self): return bool(self._settings.get("idleEnabled", False))

    @Property(str, notify=settingsChanged)
    def idleText(self): return str(self._settings.get("idleText", "Pausado."))

    @Property(bool, notify=settingsChanged)
    def instrumentalEnabled(self): return bool(self._settings.get("instrumentalEnabled", True))

    @Property(str, notify=settingsChanged)
    def instrumentalText(self): return str(self._settings.get("instrumentalText", "{title} — {artist}"))

    def _change_setting(self, key, value):
        self._settings[key] = value
        self._save_settings()
        self.settingsChanged.emit()

    @Slot(bool)
    def setLiquidGlassEnabled(self, enabled): self._change_setting("liquidGlassEnabled", enabled)

    @Slot(bool)
    def setClockGlassEnabled(self, enabled): self._change_setting("clockGlassEnabled", enabled)

    @Slot(int)
    def setWaveIntensity(self, value): self._change_setting("waveIntensity", max(0, min(150, value)))

    @Slot(int)
    def setStretchIntensity(self, value): self._change_setting("stretchIntensity", max(0, min(150, value)))

    @Slot(int)
    def setReflectionIntensity(self, value): self._change_setting("reflectionIntensity", max(0, min(150, value)))

    @Slot(bool)
    def setLightweightMode(self, enabled): self._change_setting("lightweightMode", enabled)

    @Slot(bool)
    def setSkipStartupCredits(self, enabled): self._change_setting("skipStartupCredits", bool(enabled))

    @Slot(int)
    def saveLyricsDelay(self, value): self._change_setting("lyricsDelayMs", max(-5000, min(5000, int(value))))

    @Slot(str)
    def setThemeMode(self, mode):
        if mode in ("auto", "light", "dark"):
            self._change_setting("textThemeMode", mode)

    @Slot(bool)
    def setEmojiEnabled(self, enabled):
        if self._active_id:
            rows = dict(self._settings.get("emojiByAccount", {}))
            row = dict(rows.get(self._active_id, {}))
            row["enabled"] = enabled
            rows[self._active_id] = row
            self._settings["emojiByAccount"] = rows
            self._settings["emojiEnabled"] = enabled
            self._save_settings()
            self.settingsChanged.emit()
        else:
            self._change_setting("emojiEnabled", enabled)

    @Slot(str, str, bool)
    def selectEmoji(self, emoji_id, name, animated=False):
        if emoji_id and not emoji_id.isdigit():
            return
        selected = {"id": emoji_id, "name": name[:64], "animated": bool(animated)}
        if self._active_id:
            rows = dict(self._settings.get("emojiByAccount", {}))
            row = dict(rows.get(self._active_id, {}))
            row["selected"] = selected
            rows[self._active_id] = row
            self._settings["emojiByAccount"] = rows
            self._settings["selectedEmoji"] = selected
            self._save_settings()
            self.settingsChanged.emit()
        else:
            self._change_setting("selectedEmoji", selected)

    @Slot(bool)
    def setIdleEnabled(self, enabled): self._change_setting("idleEnabled", enabled)

    @Slot(str)
    def saveIdleText(self, text): self._change_setting("idleText", text[:128])

    @Slot(bool)
    def setInstrumentalEnabled(self, enabled): self._change_setting("instrumentalEnabled", enabled)

    @Slot(str)
    def saveInstrumentalText(self, text): self._change_setting("instrumentalText", text[:128])

    def _runtime_options(self):
        result = self._settings.copy()
        result["selectedEmoji"] = self.selectedEmoji
        result["emojiEnabled"] = self.emojiEnabled
        return result

    def _save_settings(self):
        try:
            temporary = SETTINGS_FILE.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(self._settings, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(temporary, SETTINGS_FILE)
        except OSError:
            self.toast.emit("Não foi possível salvar a preferência.")

    def _compute_auto_theme(self):
        path = QUrl(self.wallpaperUrl).toLocalFile()
        image = QImage(path)
        if image.isNull():
            self._auto_theme = "dark"
            return
        image = image.scaled(24, 24, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        total = 0.0
        for y in range(image.height()):
            for x in range(image.width()):
                pixel = image.pixelColor(x, y)
                total += 0.2126 * pixel.redF() + 0.7152 * pixel.greenF() + 0.0722 * pixel.blueF()
        self._auto_theme = "light" if total / (image.width() * image.height()) > 0.53 else "dark"

    @Slot(object)
    def _media_update(self, info):
        title = info.get("title", "")
        if title and title != self._title:
            self._lyric = "Letras desativadas." if not self._running else "Buscando letra…"
        self._title = title or "Nenhuma música"
        self._artist = info.get("artist") or ("Artista desconhecido" if title else "Abra o Spotify ou outro app de música")
        self._position = float(info.get("position", 0))
        self._duration = float(info.get("duration", 0))
        self._playing = bool(info.get("playing", False))
        self._artwork_url = info.get("artwork", "")
        if not title and not self._running:
            self._lyric = "Aguardando reprodução."
        self.mediaChanged.emit()

    @Slot(object, object)
    def _lyric_update(self, info, line):
        text, _ = lyrics.build_status(info or {}, line, self._runtime_options(), bool(info))
        self._lyric = text or ("Status desativado neste trecho." if info else "Status oculto durante a pausa.")
        self.mediaChanged.emit()

    @Slot()
    def startStopSync(self):
        if self._sync and self._sync.isRunning():
            lyrics.STOP_EVENT.set()
            self.toast.emit("Encerrando sincronização…")
            return
        if not lyrics.DISCORD_TOKEN:
            self.toast.emit("Conecte o Discord para ativar o status.")
            return
        self._start(False)

    @Slot()
    def startPreview(self):
        if self._sync and self._sync.isRunning():
            lyrics.STOP_EVENT.set()
            self.toast.emit("Encerrando sessão…")
            return
        self._start(True)

    @Slot()
    def togglePlayback(self): self._monitor.command("try_toggle_play_pause_async")

    @Slot()
    def nextTrack(self): self._monitor.command("try_skip_next_async")

    @Slot()
    def previousTrack(self): self._monitor.command("try_skip_previous_async")

    def _start(self, preview):
        self._preview, self._running = preview, True
        self._sync = _SyncWorker(preview, self._interval, options_provider=self._runtime_options, parent=self)
        self._sync.update.connect(self._lyric_update)
        self._sync.failed.connect(self.toast.emit)
        self._sync.finished.connect(self._sync_finished)
        self._sync.start()
        self.stateChanged.emit()
        self.toast.emit("Teste de letras iniciado" if preview else "Sincronização iniciada")

    @Slot()
    def _sync_finished(self):
        worker, self._sync = self._sync, None
        if worker:
            worker.deleteLater()
        self._running = self._preview = False
        self._lyric = "Letras desativadas." if self._playing else "Aguardando reprodução."
        self.mediaChanged.emit()
        self.stateChanged.emit()

    def _use_cached_profile(self, account_id):
        row = self._store.records.get(account_id, {})
        self._active_id = account_id
        self._profile_name, self._remote_avatar = row.get("name", "Conta"), row.get("avatar", "")
        self._profile_valid = bool(row)
        self._available_emojis = list(UNICODE_EMOJIS) + list(row.get("emojis", []))
        self._sync_active_emoji_settings()

    def _invalidate_account_requests(self):
        self._request_serial += 1
        self._emoji_serial += 1
        for worker in self._emoji_workers:
            worker.requestInterruption()
        self._emoji_loading = False

    def _request_profile(self, token, kind):
        self._invalidate_account_requests()
        serial = self._request_serial
        self._account_busy = True
        self.profileChanged.emit()
        worker = _ProfileWorker(token, self)
        worker.result.connect(lambda data, s=serial, t=token, k=kind: self._profile_result(data, s, t, k))
        worker.finished.connect(lambda w=worker: self._profile_workers.remove(w) if w in self._profile_workers else None)
        worker.finished.connect(worker.deleteLater)
        self._profile_workers.append(worker)
        worker.start()

    def _profile_result(self, data, serial, token, kind):
        if self._closing or serial != self._request_serial:
            return
        self._account_busy = False
        if data.get("valid"):
            try:
                self._store.upsert(data, token)
                lyrics.save_token(token)
                lyrics.DISCORD_TOKEN = token
                self._use_cached_profile(data["id"])
                if self._settings.get("avatar"):
                    self._store.update(self._active_id, avatarOverride=self._settings.pop("avatar"))
                    self._save_settings()
            except OSError:
                self.toast.emit("Não foi possível salvar esta conta. Confira o chaveiro do sistema." if sys.platform == "linux" else "Não foi possível salvar esta conta no Windows.")
            else:
                if kind == "link":
                    self.toast.emit("Conta vinculada.")
                self.settingsChanged.emit()
        else:
            if kind == "refresh" and data.get("invalid"):
                self._profile_valid = False
            self.toast.emit(data.get("error") or "Não foi possível conectar ao Discord.")
        self.profileChanged.emit()

    @Slot(str)
    def saveToken(self, text):
        if self._closing:
            return
        token = text.strip()
        if not token:
            self.toast.emit("Cole o token do Discord.")
            return
        if self._running:
            self.toast.emit("Pare a sincronização antes de trocar a conta.")
            return
        self._request_profile(token, "link")

    @Slot()
    def clearToken(self): self.logout()

    @Slot()
    def logout(self):
        if self._running:
            self.toast.emit("Pare a sincronização antes de sair da conta.")
            return
        self._invalidate_account_requests()
        self._account_busy = False
        try:
            self._store.set_active("")
            Path(lyrics._token_file()).unlink(missing_ok=True)
        except OSError:
            self.toast.emit("Não foi possível sair da conta.")
            return
        lyrics.DISCORD_TOKEN = ""
        self._active_id = self._remote_avatar = ""
        self._profile_name = "Conta"
        self._profile_valid = False
        self._available_emojis = list(UNICODE_EMOJIS)
        self._sync_active_emoji_settings()
        self.profileChanged.emit()
        self.settingsChanged.emit()
        self.toast.emit("Conta desconectada.")

    @Slot(str)
    def switchAccount(self, account_id):
        if self._closing or self._running:
            self.toast.emit("Pare a sincronização antes de trocar a conta.")
            return
        if account_id not in self._store.records:
            return
        try:
            token = self._store.token(account_id)
        except (OSError, ValueError, KeyError):
            self.toast.emit("Não foi possível abrir esta conta. Vincule o token novamente.")
            return
        self._request_profile(token, "link")

    @Slot(str)
    def removeAccount(self, account_id):
        if self._running:
            self.toast.emit("Pare a sincronização antes de remover uma conta.")
            return
        if account_id == self._active_id:
            self.logout()
            if self._active_id:
                return
        self._invalidate_account_requests()
        self._account_busy = False
        try:
            self._store.remove(account_id)
        except OSError:
            self.toast.emit("Não foi possível remover esta conta.")
            return
        self.profileChanged.emit()

    @Slot()
    def refreshProfile(self):
        if self._closing or self._account_busy or not lyrics.DISCORD_TOKEN:
            return
        self._request_profile(lyrics.DISCORD_TOKEN, "refresh")

    @Slot()
    def refreshEmojis(self):
        if self._closing or self._emoji_loading:
            return
        if not lyrics.DISCORD_TOKEN:
            self.toast.emit("Conecte o Discord para buscar os emojis.")
            return
        self._emoji_serial += 1
        serial, account_id = self._emoji_serial, self._active_id
        self._emoji_loading = True
        self.profileChanged.emit()
        worker = _EmojiWorker(lyrics.DISCORD_TOKEN, self)
        worker.result.connect(lambda data, s=serial, a=account_id: self._emojis_result(data, s, a))
        worker.finished.connect(lambda w=worker: self._emoji_workers.remove(w) if w in self._emoji_workers else None)
        worker.finished.connect(worker.deleteLater)
        self._emoji_workers.append(worker)
        worker.start()

    def _emojis_result(self, data, serial, account_id):
        if self._closing or serial != self._emoji_serial or account_id != self._active_id:
            return
        self._emoji_loading = False
        items = data.get("items", [])
        if items or not data.get("error"):
            self._available_emojis = list(UNICODE_EMOJIS) + items
            try:
                self._store.update(account_id, emojis=items)
            except OSError:
                pass
        if data.get("error"):
            self.toast.emit(data["error"])
        self.profileChanged.emit()

    @Slot(float)
    def saveInterval(self, value):
        if not math.isfinite(value):
            return
        try:
            self._interval = lyrics.clamp_interval(value)
            lyrics.save_interval(self._interval)
            self.settingsChanged.emit()
            self.toast.emit("Intervalo salvo. Vale a partir da próxima sincronização.")
        except OSError:
            self.toast.emit("Não foi possível salvar o intervalo.")

    @Slot(bool)
    def setAutostart(self, enabled):
        if sys.platform == "linux":
            from linux_desktop import set_autostart
            try:
                set_autostart(enabled)
            except OSError:
                self.toast.emit("Não foi possível atualizar a inicialização automática.")
            self.settingsChanged.emit()
            return
        try:
            path = _startup_path()
            if enabled:
                path.parent.mkdir(parents=True, exist_ok=True)
                target = Path(sys.executable) if getattr(sys, "frozen", False) else Path(sys.executable).with_name("pythonw.exe")
                script = Path(__file__).resolve().with_name("app.py")
                args = "--background" if getattr(sys, "frozen", False) else f'"{script}" --background'
                command = f'"{target}" {args}'.replace('"', '""')
                path.write_text(f'Set sh = CreateObject("WScript.Shell")\r\nsh.Run "{command}", 0, False\r\n', encoding="utf-8")
            else:
                path.unlink(missing_ok=True)
            self.settingsChanged.emit()
        except OSError:
            self.toast.emit("Não foi possível atualizar a inicialização do Windows.")
            self.settingsChanged.emit()

    @Slot()
    def chooseAvatar(self):
        if not self._active_id:
            self.toast.emit("Conecte uma conta antes de escolher a foto.")
            return
        path, _ = QFileDialog.getOpenFileName(None, "Escolher foto de perfil", "", "Imagens (*.png *.jpg *.jpeg *.webp *.gif)")
        if path:
            try:
                self._store.update(self._active_id, avatarOverride=QUrl.fromLocalFile(path).toString())
            except OSError:
                self.toast.emit("Não foi possível salvar esta foto.")
            self.profileChanged.emit()

    @Slot()
    def chooseWallpaper(self):
        path, _ = QFileDialog.getOpenFileName(None, "Escolher wallpaper", "", "Imagens (*.png *.jpg *.jpeg *.webp)")
        if path:
            self._settings["wallpaper"] = QUrl.fromLocalFile(path).toString()
            self._compute_auto_theme()
            self._save_settings()
            self.settingsChanged.emit()

    @Slot()
    def resetWallpaper(self):
        self._settings.pop("wallpaper", None)
        self._compute_auto_theme()
        self._save_settings()
        self.settingsChanged.emit()

    @Slot(result=bool)
    def shutdown(self):
        """Request cooperative shutdown; Qt keeps processing until workers finish."""
        if not self._closing:
            self._closing = True
            self._request_serial += 1
            self._emoji_serial += 1
            self._monitor.stop()
            lyrics.STOP_EVENT.set()
            if self._sync:
                self._sync.request_stop()
            for worker in self._profile_workers + self._emoji_workers:
                worker.requestInterruption()
        workers = [self._monitor, self._sync, *self._profile_workers, *self._emoji_workers]
        return not any(worker is not None and worker.isRunning() for worker in workers)
