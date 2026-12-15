"""Linux desktop playback through the MPRIS session bus."""
import asyncio
from datetime import datetime, timedelta, timezone
from enum import Enum
from types import SimpleNamespace
from weakref import WeakKeyDictionary

from dbus_next import Message, MessageType
from dbus_next.aio import MessageBus

PLAYER = 'org.mpris.MediaPlayer2.Player'
PATH = '/org/mpris/MediaPlayer2'
_managers = WeakKeyDictionary()


class PlaybackStatus(Enum):
    PLAYING = 'Playing'
    PAUSED = 'Paused'
    STOPPED = 'Stopped'


def value(item, default=None):
    return getattr(item, 'value', default)


class Session:
    def __init__(self, manager):
        self.manager = manager
        self.name = None
        self.properties = {}
        self.updated = datetime.now(timezone.utc)

    async def try_get_media_properties_async(self):
        names = await self.manager.call('org.freedesktop.DBus', '/org/freedesktop/DBus',
            'org.freedesktop.DBus', 'ListNames')
        candidates = []
        for name in sorted(n for n in names[0] if n.startswith('org.mpris.MediaPlayer2.')):
            try:
                props = (await self.manager.call(name, PATH, 'org.freedesktop.DBus.Properties',
                    'GetAll', 's', [PLAYER]))[0]
                candidates.append((name, props))
            except (OSError, RuntimeError, asyncio.TimeoutError):
                continue
        # Prefer a playing source, then retain the previously selected player.
        candidates.sort(key=lambda row: (value(row[1].get('PlaybackStatus')) != 'Playing', row[0] != self.name))
        self.name, self.properties = candidates[0] if candidates else (None, {})
        self.updated = datetime.now(timezone.utc)
        metadata = value(self.properties.get('Metadata'), {})
        art = value(metadata.get('mpris:artUrl'), '')
        return SimpleNamespace(title=value(metadata.get('xesam:title'), ''),
            artist=', '.join(value(metadata.get('xesam:artist'), [])), thumbnail=None,
            artwork=art if art.startswith(('https://', 'http://', 'file://')) else '')

    def get_playback_info(self):
        status = value(self.properties.get('PlaybackStatus'), 'Stopped')
        return SimpleNamespace(playback_status=PlaybackStatus(status) if status in {s.value for s in PlaybackStatus} else PlaybackStatus.STOPPED)

    def get_timeline_properties(self):
        metadata = value(self.properties.get('Metadata'), {})
        return SimpleNamespace(position=timedelta(microseconds=max(0, value(self.properties.get('Position'), 0))),
            start_time=timedelta(), end_time=timedelta(microseconds=max(0, value(metadata.get('mpris:length'), 0))),
            last_updated_time=self.updated)

    async def command(self, method):
        if self.name:
            await self.manager.call(self.name, PATH, PLAYER, method)

    async def try_toggle_play_pause_async(self):
        await self.command('PlayPause')

    async def try_skip_next_async(self):
        await self.command('Next')

    async def try_skip_previous_async(self):
        await self.command('Previous')


class MediaManager:
    def __init__(self, bus):
        self.bus = bus
        self.session = Session(self)

    @classmethod
    async def request_async(cls):
        loop = asyncio.get_running_loop()
        manager = _managers.get(loop)
        if manager is None or not manager.bus.connected:
            manager = cls(await asyncio.wait_for(MessageBus().connect(), 4))
            _managers[loop] = manager
        return manager

    def get_current_session(self):
        return self.session

    async def call(self, destination, path, interface, member, signature='', body=None):
        reply = await asyncio.wait_for(self.bus.call(Message(destination=destination, path=path,
            interface=interface, member=member, signature=signature, body=body or [])), 4)
        if reply.message_type == MessageType.ERROR:
            raise RuntimeError('O player não respondeu ao MPRIS.')
        return reply.body
