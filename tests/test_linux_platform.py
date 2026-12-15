"""Isolated Linux integration tests; never access personal accounts or players."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import app_paths
import linux_desktop


class DesktopTests(unittest.TestCase):
    def test_xdg_profile(self):
        with patch('sys.platform', 'linux'), patch.dict(os.environ, {'XDG_DATA_HOME': '/tmp/verso-test-data', 'VERSO_DATA_DIR': ''}):
            self.assertEqual(app_paths.data_dir_path().as_posix(), '/tmp/verso-test-data/verso')

    def test_autostart_keeps_persistent_appimage_path(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'XDG_CONFIG_HOME': folder, 'APPIMAGE': '/home/user/My Apps/Verso.AppImage'}):
            linux_desktop.set_autostart(True)
            text = linux_desktop.startup_path().read_text()
            self.assertIn('"/home/user/My Apps/Verso.AppImage" "--background"', text)
            self.assertNotIn('/tmp/.mount_', text)
            linux_desktop.set_autostart(False)
            self.assertFalse(linux_desktop.startup_path().exists())


@unittest.skipUnless(sys.platform == 'linux', 'Linux D-Bus dependency')
class MediaTests(unittest.IsolatedAsyncioTestCase):
    async def test_active_token_never_written_as_plaintext(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'VERSO_DATA_DIR': folder, 'DISCORD_TOKEN': ''}):
            import lyrics
            saved = {}
            with patch('keyring.backends.SecretService.Keyring') as backend:
                backend.return_value.set_password.side_effect = lambda service, key, token: saved.update({key: token})
                backend.return_value.get_password.side_effect = lambda service, key: saved.get(key)
                lyrics.save_token('isolated-test-secret')
                content = Path(lyrics._token_file()).read_text()
                self.assertNotIn('isolated-test-secret', content)
                self.assertTrue(content.startswith('keyring:'))
                self.assertEqual(lyrics.load_token(), 'isolated-test-secret')
                lyrics.save_token('')
                self.assertEqual(lyrics.load_token(), '')

    @unittest.skipUnless(os.environ.get('DBUS_SESSION_BUS_ADDRESS'), 'Private test session bus required')
    async def test_real_mpris_session_bus(self):
        from dbus_next import Variant
        from dbus_next.aio import MessageBus
        from dbus_next.constants import PropertyAccess
        from dbus_next.service import ServiceInterface, dbus_property, method
        from linux_media import MediaManager, PLAYER, PATH, PlaybackStatus

        class Player(ServiceInterface):
            def __init__(self):
                super().__init__(PLAYER)
                self.next_called = False

            @dbus_property(access=PropertyAccess.READ)
            def PlaybackStatus(self) -> 's':
                return 'Playing'

            @dbus_property(access=PropertyAccess.READ)
            def Position(self) -> 'x':
                return 4500000

            @dbus_property(access=PropertyAccess.READ)
            def Metadata(self) -> 'a{sv}':
                return {'xesam:title': Variant('s', 'Verso isolated test'),
                        'xesam:artist': Variant('as', ['Test artist'])}

            @method()
            def Next(self):
                self.next_called = True

        server = await MessageBus().connect()
        client = await MessageBus().connect()
        player = Player()
        try:
            server.export(PATH, player)
            await server.request_name('org.mpris.MediaPlayer2.versotest')
            manager = MediaManager(client)
            session = manager.get_current_session()
            props = await session.try_get_media_properties_async()
            self.assertEqual(props.title, 'Verso isolated test')
            self.assertEqual(session.get_playback_info().playback_status, PlaybackStatus.PLAYING)
            self.assertEqual(session.get_timeline_properties().position.total_seconds(), 4.5)
            await session.try_skip_next_async()
            self.assertTrue(player.next_called)
        finally:
            server.disconnect()
            client.disconnect()

    async def test_player_selection_timeline_and_controls(self):
        from dbus_next import Variant
        from linux_media import Session, PlaybackStatus
        def properties(status, title):
            return {'PlaybackStatus': Variant('s', status), 'Position': Variant('x', 2500000),
                'Metadata': Variant('a{sv}', {'xesam:title': Variant('s', title),
                    'xesam:artist': Variant('as', ['Artist']), 'mpris:length': Variant('x', 120000000)})}
        manager = AsyncMock()
        async def call(destination, path, interface, member, *args):
            if member == 'ListNames':
                return [['org.mpris.MediaPlayer2.paused', 'org.mpris.MediaPlayer2.playing']]
            if member == 'GetAll':
                return [properties('Playing' if destination.endswith('playing') else 'Paused', destination)]
            return []
        manager.call.side_effect = call
        session = Session(manager)
        props = await session.try_get_media_properties_async()
        self.assertTrue(props.title.endswith('playing'))
        self.assertEqual(session.get_playback_info().playback_status, PlaybackStatus.PLAYING)
        self.assertEqual(session.get_timeline_properties().position.total_seconds(), 2.5)
        self.assertEqual(session.get_timeline_properties().end_time.total_seconds(), 120)
        await session.try_toggle_play_pause_async()
        self.assertEqual(manager.call.call_args.args[-1], 'PlayPause')

    async def test_no_players_resets_previous_metadata(self):
        from linux_media import Session, PlaybackStatus
        manager = AsyncMock()
        manager.call.return_value = [[]]
        session = Session(manager)
        session.name = 'org.mpris.MediaPlayer2.gone'
        props = await session.try_get_media_properties_async()
        self.assertEqual(props.title, '')
        self.assertIsNone(session.name)
        self.assertEqual(session.get_playback_info().playback_status, PlaybackStatus.STOPPED)


if __name__ == '__main__':
    unittest.main()
