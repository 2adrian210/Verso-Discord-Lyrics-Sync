"""Isolated data and Qt lifecycle checks; no credentials or Discord requests."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QTimer, Signal
from PySide6.QtGui import QIcon, QPixmap, QWindow
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

import app_paths
from account_store import AccountStore
from verso_tray import SingleInstance, VersoTray


class StorageTests(unittest.TestCase):
    def test_migration_is_allowlisted_and_never_overwrites_or_removes(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            old, new = base / "old", base / "new"
            old.mkdir()
            new.mkdir()
            for filename in app_paths.LEGACY_DATA_FILES:
                (old / filename).write_bytes(b"test fixture")
            (old / "app.py").write_text("not data", encoding="utf-8")
            (old / "assets").mkdir()
            (new / "ui-settings.json").write_bytes(b"new settings")
            app_paths.migrate_legacy_data(new, [old])
            self.assertEqual(set(p.name for p in new.iterdir()), set(app_paths.LEGACY_DATA_FILES))
            self.assertEqual((new / "ui-settings.json").read_bytes(), b"new settings")
            self.assertEqual((old / "ui-settings.json").read_bytes(), b"test fixture")
            self.assertEqual((new / "token.txt").read_bytes(), b"test fixture")
            (old / "token.txt").write_bytes(b"changed legacy fixture")
            app_paths.migrate_legacy_data(new, [old])
            self.assertEqual((new / "token.txt").read_bytes(), b"test fixture")

    def test_default_data_survives_executable_move(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            legacy = base / "legacy"
            legacy.mkdir()
            (legacy / "interval.txt").write_text("8", encoding="ascii")
            with patch.dict(os.environ, {"LOCALAPPDATA": str(base / "local"), "VERSO_DATA_DIR": ""}), \
                    patch.object(app_paths, "legacy_directories", return_value=(legacy,)):
                first = app_paths.runtime_path("interval.txt")
                first.write_text("12", encoding="ascii")
                with patch.object(app_paths.sys, "executable", str(base / "new-install" / "Verso.exe")):
                    second = app_paths.runtime_path("interval.txt")
                self.assertEqual(first, base / "local" / "Verso" / "interval.txt")
                self.assertEqual(first, second)
                self.assertEqual(second.read_text(encoding="ascii"), "12")

    def test_override_is_isolated_and_account_store_creates_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = Path(directory) / "isolated"
            with patch.dict(os.environ, {"VERSO_DATA_DIR": str(profile)}), \
                    patch.object(app_paths, "migrate_legacy_data") as migrate:
                self.assertEqual(app_paths.runtime_path(), profile.resolve())
                migrate.assert_not_called()
            store = AccountStore(profile / "nested" / "accounts.json")
            store.set_active("")
            self.assertTrue(store.path.is_file())


class FakeBackend(QObject):
    stateChanged = Signal()

    def __init__(self):
        super().__init__()
        self.running = True
        self.stops = 0
        self.shutdown_calls = 0

    def startStopSync(self):
        self.stops += 1
        self.running = not self.running
        self.stateChanged.emit()

    def shutdown(self):
        self.shutdown_calls += 1
        return self.shutdown_calls >= 3


class TrayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        pixmap = QPixmap(16, 16)
        pixmap.fill()
        cls.app.setWindowIcon(QIcon(pixmap))

    def tearDown(self):
        self.app.processEvents()

    def test_native_activation_close_pause_resume_and_explicit_exit(self):
        backend, window = FakeBackend(), QWindow()
        with patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=True):
            controller = VersoTray(self.app, backend, window)
        window.show()
        self.app.processEvents()
        self.assertTrue(window.isVisible())
        self.assertFalse(window.close())  # The tray deliberately intercepts Close.
        self.app.processEvents()
        self.assertFalse(window.isVisible())
        self.assertEqual(backend.shutdown_calls, 0)
        controller.tray.activated.emit(QSystemTrayIcon.ActivationReason.DoubleClick)
        self.app.processEvents()
        self.assertTrue(window.isVisible())
        controller.pause_action.trigger()
        self.assertFalse(backend.running)
        self.assertEqual(controller.pause_action.text(), "Retomar sincronização")
        controller.pause_action.trigger()
        self.assertTrue(backend.running)
        self.assertEqual(backend.stops, 2)
        controller.request_exit()
        self.assertFalse(controller.finished)
        QTest.qWait(180)
        self.assertTrue(controller.finished)
        self.assertFalse(window.isVisible())
        self.assertFalse(controller.tray.isVisible())
        self.app.removeEventFilter(controller)
        window.removeEventFilter(controller)
        controller.deleteLater()
        window.deleteLater()

    def test_no_tray_close_finishes_cooperatively(self):
        backend, window = FakeBackend(), QWindow()
        controller = VersoTray(self.app, backend, window, enable_tray=False)
        window.show()
        self.app.processEvents()
        window.close()
        self.assertTrue(controller.shutting_down)
        QTest.qWait(180)
        self.assertTrue(controller.finished)
        self.app.removeEventFilter(controller)
        window.removeEventFilter(controller)
        controller.deleteLater()
        window.deleteLater()

    def test_second_instance_activates_the_existing_window(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"VERSO_DATA_DIR": directory}):
            first, second = SingleInstance(), SingleInstance()
            opened = []
            first.set_activation_handler(lambda: opened.append(True))
            try:
                self.assertTrue(first.acquire())
                self.assertFalse(second.acquire())
                deadline = time.monotonic() + 1.5
                while not opened and time.monotonic() < deadline:
                    QTest.qWait(10)
                self.assertEqual(opened, [True])
            finally:
                first.close()
                second.close()


if __name__ == "__main__":
    unittest.main()
