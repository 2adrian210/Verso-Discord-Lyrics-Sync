"""Exercise real Qt startup/exit using an empty, isolated user profile."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]


class AppRuntimeTests(unittest.TestCase):
    def run_isolated(self, arguments, directory):
        environment = dict(os.environ, VERSO_DATA_DIR=str(directory), DISCORD_TOKEN="")
        result = subprocess.run([sys.executable, *arguments], cwd=ROOT, env=environment,
                                capture_output=True, text=True, timeout=25)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def test_capture_really_exits_without_retained_tray_or_workers(self):
        with tempfile.TemporaryDirectory() as directory:
            capture = Path(directory) / "capture.png"
            result = self.run_isolated(["app.py", "--capture", str(capture),
                                       "--quit-after-capture", "--pane", "settings"], directory)
            self.assertTrue(capture.is_file())
            self.assertIn("Glass shader log: no errors", result.stdout)

    def test_background_uses_same_window_without_intro_and_quits(self):
        script = '''
import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QSystemTrayIcon
import verso_tray
errors = []
class CheckingTray(verso_tray.VersoTray):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        QTimer.singleShot(400, self.check)
    def check(self):
        try:
            assert self.window.property("startupVisible") is False
            if self.available:
                assert not self.window.isVisible()
                self.tray.activated.emit(QSystemTrayIcon.ActivationReason.DoubleClick)
                assert self.window.isVisible()
                self.window.close()
                assert not self.window.isVisible()
                assert not self.shutting_down
            else:
                assert self.window.isVisible()
        except Exception as error:
            errors.append(repr(error))
        finally:
            self.request_exit()
verso_tray.VersoTray = CheckingTray
sys.argv = ["app.py", "--background"]
import app
result = app.main()
if errors:
    print("background lifecycle errors:", errors)
    sys.exit(1)
sys.exit(result or 0)
'''
        with tempfile.TemporaryDirectory() as directory:
            self.run_isolated(["-c", script], directory)

    def test_quit_without_an_instance_does_not_load_sync_or_create_data(self):
        script = '''
import sys
sys.modules["lyrics"] = None
sys.modules["verso_backend"] = None
sys.argv = ["app.py", "--quit"]
import app
sys.exit(app.main() or 0)
'''
        with tempfile.TemporaryDirectory() as directory:
            profile = Path(directory) / "not-created"
            self.run_isolated(["-c", script], profile)
            self.assertFalse(profile.exists())

    def test_quit_command_cleanly_stops_the_existing_background_app(self):
        script = '''
import sys
from pathlib import Path
from PySide6.QtCore import QTimer
import verso_tray
ready = Path(sys.argv[1])
class ReadyTray(verso_tray.VersoTray):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        QTimer.singleShot(0, lambda: ready.write_text("ready", encoding="ascii"))
verso_tray.VersoTray = ReadyTray
sys.argv = ["app.py", "--background"]
import app
sys.exit(app.main() or 0)
'''
        with tempfile.TemporaryDirectory() as directory:
            profile, ready = Path(directory) / "profile", Path(directory) / "ready"
            environment = dict(os.environ, VERSO_DATA_DIR=str(profile), DISCORD_TOKEN="")
            process = subprocess.Popen([sys.executable, "-c", script, str(ready)], cwd=ROOT,
                                       env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                deadline = time.monotonic() + 12
                while not ready.exists() and process.poll() is None and time.monotonic() < deadline:
                    time.sleep(.05)
                self.assertTrue(ready.exists(), "Background app did not become ready")
                self.run_isolated(["app.py", "--quit"], profile)
                stdout, stderr = process.communicate(timeout=8)
                self.assertEqual(process.returncode, 0, stdout + stderr)
            finally:
                if process.poll() is None:
                    process.terminate()  # Only this test-owned, isolated process.
                    process.communicate(timeout=5)


if __name__ == "__main__":
    unittest.main()
