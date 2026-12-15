"""Exercise AppRun with a disposable executable, never the real application."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


@unittest.skipUnless(sys.platform == 'linux', 'Linux shell launcher')
class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(prefix='verso-launcher-test-')
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.launcher = self.root / 'AppRun'
        shutil.copyfile(Path(__file__).resolve().parents[1] / 'packaging/linux/AppRun', self.launcher)
        executable = self.root / 'usr/verso/Verso'
        executable.parent.mkdir(parents=True)
        executable.write_text('#!' + sys.executable + '\n' + '''
import json, os, sys
keys = ['QT_PLUGIN_PATH', 'QT_QPA_PLATFORM_PLUGIN_PATH', 'QT_QPA_PLATFORMTHEME',
        'QML2_IMPORT_PATH', 'QML_IMPORT_PATH', 'QT_QPA_PLATFORM', 'LIBGL_ALWAYS_SOFTWARE',
        'QT_QUICK_CONTROLS_STYLE', 'QT_QUICK_CONTROLS_FALLBACK_STYLE', 'QT_STYLE_OVERRIDE', 'QT_QUICK_BACKEND']
with open(os.environ['TEST_RECORD'], 'a') as output:
    output.write(json.dumps({'env': {k: os.environ.get(k) for k in keys}, 'args': sys.argv[1:]}) + '\\n')
if os.environ.get('TEST_ABORT') == '1' and os.environ.get('LIBGL_ALWAYS_SOFTWARE') != '1':
    sys.exit(134)
''', encoding='utf-8')
        executable.chmod(0o700)
        self.record = self.root / 'calls.jsonl'
        self.env = os.environ.copy()
        for key in ('QT_PLUGIN_PATH', 'QT_QPA_PLATFORM_PLUGIN_PATH', 'QT_QPA_PLATFORMTHEME',
                    'QML2_IMPORT_PATH', 'QML_IMPORT_PATH', 'QT_QPA_PLATFORM', 'VERSO_QPA_PLATFORM',
                    'DISPLAY', 'WAYLAND_DISPLAY', 'LIBGL_ALWAYS_SOFTWARE', 'TEST_ABORT'):
            self.env.pop(key, None)
        self.env.update(HOME=str(self.root), XDG_STATE_HOME=str(self.root / 'state'),
                        VERSO_DATA_DIR=str(self.root / 'profile'), TEST_RECORD=str(self.record))

    def run_launcher(self, *arguments):
        result = subprocess.run(['sh', str(self.launcher), *arguments], env=self.env,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        return [json.loads(line) for line in self.record.read_text().splitlines()]

    def test_removes_host_qt_plugin_and_import_paths(self):
        names = ('QT_PLUGIN_PATH', 'QT_QPA_PLATFORM_PLUGIN_PATH', 'QT_QPA_PLATFORMTHEME',
                 'QML2_IMPORT_PATH', 'QML_IMPORT_PATH')
        self.env.update({name: '/host/incompatible/qt' for name in names})
        call = self.run_launcher()[0]
        for name in names:
            self.assertIsNone(call['env'][name])

    def test_display_selects_xcb_despite_global_wayland_setting(self):
        self.env.update(DISPLAY=':99', WAYLAND_DISPLAY='wayland-0', QT_QPA_PLATFORM='wayland')
        call = self.run_launcher()[0]
        self.assertEqual(call['env']['QT_QPA_PLATFORM'], 'xcb;wayland')

    def test_kde_controls_style_does_not_override_the_bundled_interface(self):
        self.env.update(QT_QUICK_CONTROLS_STYLE='org.kde.desktop', QT_STYLE_OVERRIDE='kvantum',
                        QT_QUICK_CONTROLS_FALLBACK_STYLE='org.kde.desktop', QT_QUICK_BACKEND='software')
        call = self.run_launcher()[0]
        self.assertEqual(call['env']['QT_QUICK_CONTROLS_STYLE'], 'Basic')
        for key in ('QT_STYLE_OVERRIDE', 'QT_QUICK_CONTROLS_FALLBACK_STYLE', 'QT_QUICK_BACKEND'):
            self.assertIsNone(call['env'][key])

    def test_explicit_verso_platform_override_is_preserved(self):
        self.env.update(DISPLAY=':99', VERSO_QPA_PLATFORM='wayland')
        self.assertEqual(self.run_launcher()[0]['env']['QT_QPA_PLATFORM'], 'wayland')

    def test_safe_mode_is_consumed_and_remaining_arguments_forwarded(self):
        call = self.run_launcher('--safe-mode', '--capture', 'test image.png')[0]
        self.assertEqual(call['env']['LIBGL_ALWAYS_SOFTWARE'], '1')
        self.assertEqual(call['args'], ['--capture', 'test image.png'])

    def test_native_abort_retries_once_using_software_gl(self):
        self.env['TEST_ABORT'] = '1'
        calls = self.run_launcher('--pane', 'settings')
        self.assertEqual(len(calls), 2)
        self.assertNotEqual(calls[0]['env']['LIBGL_ALWAYS_SOFTWARE'], '1')
        self.assertEqual(calls[1]['env']['LIBGL_ALWAYS_SOFTWARE'], '1')
        self.assertEqual(calls[1]['args'], ['--pane', 'settings'])


if __name__ == '__main__':
    unittest.main()
