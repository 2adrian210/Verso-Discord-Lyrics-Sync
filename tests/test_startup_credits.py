"""Verify the credits preference across cold Qt scenes, without accounts or network."""
from __future__ import annotations

from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Property, Qt, QUrl, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import verso_backend
from surface_input import SurfaceInput


class QuietMonitor(QObject):
    update = Signal(object)

    def start(self): pass
    def stop(self): pass
    def isRunning(self): return False


class HiddenCursor(QObject):
    x = Property(float, lambda self: 0.0, constant=True)
    y = Property(float, lambda self: 0.0, constant=True)
    visible = Property(bool, lambda self: False, constant=True)


class StartupCreditsScenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])
        cls.application.setQuitOnLastWindowClosed(False)
        QFontDatabase.addApplicationFont(str(ROOT / "assets/fonts/DMSans.ttf"))

    def setUp(self):
        self.cleanup = ExitStack()
        self.addCleanup(self.cleanup.close)
        self.directory = Path(self.cleanup.enter_context(tempfile.TemporaryDirectory()))
        self.settings = self.directory / "ui-settings.json"
        self.cleanup.enter_context(patch.dict(os.environ, {"VERSO_DATA_DIR": str(self.directory), "DISCORD_TOKEN": ""}))
        self.cleanup.enter_context(patch.object(verso_backend, "SETTINGS_FILE", self.settings))
        self.cleanup.enter_context(patch.object(verso_backend, "ACCOUNTS_FILE", self.directory / "accounts.json"))
        self.cleanup.enter_context(patch.object(verso_backend, "_MediaWorker", QuietMonitor))
        self.cleanup.enter_context(patch.object(verso_backend.lyrics, "DISCORD_TOKEN", ""))
        self.cleanup.enter_context(patch.object(verso_backend.lyrics, "load_interval", return_value=8))
        self.cleanup.enter_context(patch.object(verso_backend.Backend, "refreshProfile", lambda self: None))
        self.network = self.cleanup.enter_context(patch.object(verso_backend.requests.sessions.Session, "request"))
        self.window = None
        self.open_scene()

    def open_scene(self):
        self.backend = verso_backend.Backend(default_wallpaper=ROOT / "assets/wallpaper.jpg")
        self.surface = SurfaceInput()
        self.cursor = HiddenCursor()
        self.engine = QQmlApplicationEngine()
        self.warnings = []
        self.engine.warnings.connect(lambda warnings: self.warnings.extend(w.toString() for w in warnings))
        self.engine.addImportPath(str(ROOT / "ui/vendor"))
        self.engine.rootContext().setContextProperty("backend", self.backend)
        self.engine.rootContext().setContextProperty("surfaceInput", self.surface)
        self.engine.rootContext().setContextProperty("cursorState", self.cursor)
        self.engine.load(QUrl.fromLocalFile(str(ROOT / "ui/Main.qml")))
        self.assertTrue(self.engine.rootObjects(), "\n".join(self.warnings))
        self.window = self.engine.rootObjects()[0]
        self.window.resize(900, 660)
        self.surface.attach(self.window)
        self.window.requestActivate()
        self.wait_until(lambda: self.window.isActive())
        if self.window.property("startupVisible"):
            self.wait_until(lambda: self.item("startupIntro").property("reveal") == 1)

    def close_scene(self):
        if self.window is None:
            return
        self.surface.attach(None)
        self.window.hide()
        self.engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertTrue(self.backend.shutdown())
        self.assertEqual(self.warnings, [])
        self.window = None

    def tearDown(self):
        self.close_scene()
        self.network.assert_not_called()

    def wait_until(self, predicate, timeout=1800):
        deadline = time.monotonic() + timeout / 1000
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(10)
        self.assertTrue(predicate(), "Qt scene did not settle before the deadline")

    def descendants(self, parent=None):
        parent = self.window.contentItem() if parent is None else parent
        yield parent
        for child in parent.childItems():
            yield from self.descendants(child)

    def item(self, name):
        found = next((item for item in self.descendants() if item.objectName() == name), None)
        self.assertIsNotNone(found, name)
        return found

    def click(self, item):
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         item.mapToScene(item.boundingRect().center()).toPoint())

    def test_checkbox_saves_for_next_launch_without_dismissing_current_credits(self):
        self.assertFalse(self.backend.skipStartupCredits)
        checkbox = self.item("splashSkipCredits")
        self.assertFalse(checkbox.property("checked"))
        for control in (checkbox, self.item("splashContinue")):
            top = control.mapToScene(control.boundingRect().topLeft())
            bottom = control.mapToScene(control.boundingRect().bottomRight())
            self.assertGreaterEqual(top.x(), 0)
            self.assertGreaterEqual(top.y(), 0)
            self.assertLessEqual(bottom.x(), self.window.width())
            self.assertLessEqual(bottom.y(), self.window.height())
        self.click(checkbox)
        self.assertTrue(checkbox.property("checked"))
        self.assertTrue(self.backend.skipStartupCredits)
        self.assertTrue(json.loads(self.settings.read_text(encoding="utf-8"))["skipStartupCredits"])
        self.assertTrue(self.window.property("startupVisible"))
        self.assertTrue(self.item("startupIntro").isVisible())
        self.click(self.item("splashContinue"))
        self.wait_until(lambda: not self.item("startupIntro").isVisible())
        self.close_scene()
        self.open_scene()
        self.assertTrue(self.backend.skipStartupCredits)
        self.assertFalse(self.window.property("startupVisible"))
        self.assertFalse(self.item("startupIntro").isVisible())

    def test_keyboard_can_mark_and_unmark_and_next_launch_keeps_credits(self):
        checkbox = self.item("splashSkipCredits")
        checkbox.forceActiveFocus()
        QTest.keyClick(self.window, Qt.Key.Key_Space)
        self.assertTrue(checkbox.property("checked"))
        self.assertTrue(self.backend.skipStartupCredits)
        QTest.keyClick(self.window, Qt.Key.Key_Space)
        self.assertFalse(checkbox.property("checked"))
        self.assertFalse(self.backend.skipStartupCredits)
        self.assertTrue(self.window.property("startupVisible"))
        self.close_scene()
        self.open_scene()
        self.assertFalse(self.backend.skipStartupCredits)
        self.assertTrue(self.window.property("startupVisible"))
        self.assertFalse(self.item("splashSkipCredits").property("checked"))

    def test_unmarked_default_keeps_credits_on_next_launch(self):
        self.click(self.item("splashContinue"))
        self.wait_until(lambda: not self.item("startupIntro").isVisible())
        self.close_scene()
        self.open_scene()
        self.assertTrue(self.window.property("startupVisible"))
        self.assertFalse(self.item("splashSkipCredits").property("checked"))
        target = ROOT / "build/credits-142.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        self.assertTrue(self.window.grabWindow().save(str(target)))


class StartupCreditsTests(unittest.TestCase):
    """Cold launches cannot share Qt's renderer after tray tests call app.quit()."""

    def run_scenario(self, name):
        with tempfile.TemporaryDirectory() as directory:
            environment = dict(os.environ, VERSO_DATA_DIR=directory, DISCORD_TOKEN="")
            result = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()),
                 "StartupCreditsScenarios." + name, "-v"],
                cwd=ROOT, env=environment, text=True, encoding="utf-8", errors="replace",
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=25,
            )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("\nOK", result.stdout)

    def test_checkbox_saves_for_next_launch_without_dismissing_current_credits(self):
        self.run_scenario(self._testMethodName)

    def test_keyboard_can_mark_and_unmark_and_next_launch_keeps_credits(self):
        self.run_scenario(self._testMethodName)

    def test_unmarked_default_keeps_credits_on_next_launch(self):
        self.run_scenario(self._testMethodName)


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(StartupCreditsTests)


if __name__ == "__main__":
    unittest.main()
