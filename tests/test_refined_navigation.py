"""Exercise the real main scene with an empty profile and offline workers."""
from __future__ import annotations

from contextlib import ExitStack
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPoint, QRect, Property, Qt, QUrl, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import verso_backend
from surface_input import SurfaceInput


ROOT = Path(__file__).resolve().parents[1]


class QuietMonitor(QObject):
    update = Signal(object)

    def start(self): pass
    def stop(self): pass
    def isRunning(self): return False


class HiddenCursor(QObject):
    x = Property(float, lambda self: 0.0, constant=True)
    y = Property(float, lambda self: 0.0, constant=True)
    visible = Property(bool, lambda self: False, constant=True)


class RefinedNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])
        cls.application.setQuitOnLastWindowClosed(False)
        QFontDatabase.addApplicationFont(str(ROOT / "assets" / "fonts" / "DMSans.ttf"))

    def setUp(self):
        self.cleanup = ExitStack()
        self.addCleanup(self.cleanup.close)
        self.directory = Path(self.cleanup.enter_context(tempfile.TemporaryDirectory()))
        self.cleanup.enter_context(patch.dict(os.environ, {"VERSO_DATA_DIR": str(self.directory), "DISCORD_TOKEN": ""}))
        self.cleanup.enter_context(patch.object(verso_backend, "SETTINGS_FILE", self.directory / "ui-settings.json"))
        self.cleanup.enter_context(patch.object(verso_backend, "ACCOUNTS_FILE", self.directory / "accounts.json"))
        self.cleanup.enter_context(patch.object(verso_backend, "_MediaWorker", QuietMonitor))
        self.cleanup.enter_context(patch.object(verso_backend.lyrics, "DISCORD_TOKEN", ""))
        self.cleanup.enter_context(patch.object(verso_backend.lyrics, "load_interval", return_value=8))
        self.cleanup.enter_context(patch.object(verso_backend.Backend, "refreshProfile", lambda self: None))
        self.network = self.cleanup.enter_context(patch.object(verso_backend.requests.sessions.Session, "request"))
        self.backend = verso_backend.Backend(default_wallpaper=ROOT / "assets" / "wallpaper.jpg")
        self.surface_input = SurfaceInput()
        self.cursor = HiddenCursor()
        self.engine = QQmlApplicationEngine()
        self.warnings = []
        self.engine.warnings.connect(lambda warnings: self.warnings.extend(w.toString() for w in warnings))
        self.engine.addImportPath(str(ROOT / "ui" / "vendor"))
        self.engine.rootContext().setContextProperty("backend", self.backend)
        self.engine.rootContext().setContextProperty("surfaceInput", self.surface_input)
        self.engine.rootContext().setContextProperty("cursorState", self.cursor)
        self.engine.setInitialProperties({"startupVisible": False})
        self.engine.load(QUrl.fromLocalFile(str(ROOT / "ui" / "Main.qml")))
        self.assertTrue(self.engine.rootObjects(), "\n".join(self.warnings))
        self.window = self.engine.rootObjects()[0]
        self.surface_input.attach(self.window)
        self.window.requestActivate()
        self.wait_until(lambda: self.item("mainContent").opacity() == 1)
        self.assertEqual(self.backend.accounts, [])
        self.assertFalse(self.backend.tokenConfigured)

    def tearDown(self):
        self.surface_input.attach(None)
        self.window.hide()
        self.engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertTrue(self.backend.shutdown())
        self.network.assert_not_called()
        self.assertEqual(self.warnings, [])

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

    def button(self, hint, parent=None):
        found = next((item for item in self.descendants(parent) if item.property("hint") == hint), None)
        self.assertIsNotNone(found, hint)
        return found

    def click(self, item):
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         item.mapToScene(item.boundingRect().center()).toPoint())

    def assert_marker_under(self, button):
        marker = self.item("dockSelectionMarker")
        self.wait_until(lambda: abs(marker.mapToScene(marker.boundingRect().center()).x()
                                    - button.mapToScene(button.boundingRect().center()).x()) < 0.5)

    def profile_caption(self):
        status = next(item for item in self.descendants() if item.property("text") == "Conectar Discord")
        return status.parentItem()

    def test_window_rejects_maximize_and_fullscreen_but_allows_minimize_and_resize(self):
        self.assertFalse(self.window.flags() & Qt.WindowType.WindowMaximizeButtonHint)
        self.assertFalse(self.window.flags() & Qt.WindowType.WindowFullscreenButtonHint)
        self.assertTrue(self.window.flags() & Qt.WindowType.WindowMinimizeButtonHint)
        self.assertFalse(any(item.property("hint") == "Maximizar" for item in self.descendants()))
        for expand in (self.window.showMaximized, self.window.showFullScreen):
            expand()
            self.wait_until(lambda: self.window.visibility() == self.window.Visibility.Windowed)
            self.assertEqual((self.window.width(), self.window.height()), (1200, 800))
        self.window.showMinimized()
        self.wait_until(lambda: self.window.visibility() == self.window.Visibility.Minimized)
        self.window.showNormal()
        self.wait_until(lambda: self.window.visibility() == self.window.Visibility.Windowed)
        self.window.resize(1000, 700)
        self.wait_until(lambda: (self.window.width(), self.window.height()) == (1000, 700))

    def test_double_click_canvas_and_title_keep_windowed_mode(self):
        for point in (QPoint(12, 400), QPoint(500, 35)):
            QTest.mouseDClick(self.window, Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier, point)
            QTest.qWait(60)
            self.assertEqual(self.window.visibility(), self.window.Visibility.Windowed)
            self.assertEqual((self.window.width(), self.window.height()), (1200, 800))
        self.assertTrue(self.item("windowDragArea").isEnabled())

    def test_every_pane_hides_clock_and_close_restores_home_at_minimum_size(self):
        self.window.resize(900, 660)
        clock = self.item("homeClock")
        self.assertTrue(clock.isVisible())
        self.assertEqual(clock.opacity(), 1)
        self.assertFalse(self.window.property("compactProfile"))
        caption = self.profile_caption()
        for pane, hint, panel_name in (
                ("account", "Conta · Ctrl+2", "accountGlass"),
                ("settings", "Ajustes · Ctrl+3", "settingsGlass"),
                ("wallpaper", "Wallpaper", "wallpaperGlass"),
                ("lyrics", "Letras e status", "lyricsSettingsGlass")):
            with self.subTest(pane=pane):
                button = self.button(hint, self.item("dockGlass"))
                self.click(button)
                self.wait_until(lambda: clock.opacity() == 0 and not clock.isVisible())
                self.assertEqual(self.window.property("pane"), pane)
                self.assertTrue(self.window.property("compactProfile"))
                self.wait_until(lambda: not caption.isVisible() and caption.opacity() == 0)
                self.assert_marker_under(button)
                panel = self.item(panel_name)
                self.wait_until(lambda: panel.isVisible() and not panel.parentItem().property("moving"))
                self.click(self.button("Fechar", panel))
                self.wait_until(lambda: clock.isVisible() and clock.opacity() == 1)
                self.assertEqual(self.window.property("pane"), "")
                self.assertFalse(self.window.property("compactProfile"))
                self.wait_until(lambda: caption.isVisible() and caption.opacity() == 1)
                self.assert_marker_under(self.button("Agora · Ctrl+1", self.item("dockGlass")))

    def test_settings_uses_full_height_with_room_for_all_controls(self):
        self.window.resize(1200, 800)
        self.click(self.button("Ajustes · Ctrl+3", self.item("dockGlass")))
        panel = self.item("settingsGlass")
        self.wait_until(lambda: panel.isVisible() and not panel.parentItem().property("moving"))
        self.assertEqual(panel.height(), 600)
        self.assertFalse(self.window.property("compactProfile"))
        scroll = self.item("preferencesScroll")
        self.assertGreater(scroll.height(), 480)
        self.assertLessEqual(panel.mapToScene(panel.boundingRect().bottomRight()).y(), self.window.height())

    def test_glass_outline_returns_after_resizing_an_open_panel(self):
        self.window.resize(1200, 800)
        self.click(self.button("Ajustes · Ctrl+3", self.item("dockGlass")))
        panel = self.item("settingsGlass")
        QTest.mouseMove(self.window, QPoint(10, 70))
        self.wait_until(lambda: not panel.parentItem().property("moving")
                        and not self.item("sceneTouchWaves").property("active"), timeout=2600)

        def lower_outline():
            QTest.qWait(80)
            image = self.window.grabWindow()
            self.assertFalse(image.isNull())
            scale = image.devicePixelRatio()
            origin = panel.mapToScene(panel.boundingRect().topLeft())
            # Compare the rendered lower rim; content and font rasterization are outside this band.
            return image.copy(QRect(round(origin.x() * scale),
                                    round((origin.y() + panel.height() - 8) * scale),
                                    round(panel.width() * scale), round(8 * scale)))

        before = lower_outline()
        self.window.resize(900, 660)
        self.wait_until(lambda: panel.height() == 500)
        self.wait_until(lambda: not self.profile_caption().isVisible())
        QTest.qWait(80)
        self.window.resize(1200, 800)
        self.wait_until(lambda: panel.height() == 600)
        self.wait_until(lambda: self.profile_caption().isVisible() and self.profile_caption().opacity() == 1)
        self.assertEqual(lower_outline(), before,
                         "The glass rim must return to the full panel height after a resize cycle")


if __name__ == "__main__":
    unittest.main()
