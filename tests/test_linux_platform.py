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
