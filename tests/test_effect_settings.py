"""Effect preferences persist in an isolated profile, without media or network work."""
from __future__ import annotations

from contextlib import ExitStack
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import QObject, Signal
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication

import verso_backend


class QuietMonitor(QObject):
    update = Signal(object)

    def start(self): pass
    def stop(self): pass
    def isRunning(self): return False


class EffectSettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self):
        self.cleanup = ExitStack()
        self.addCleanup(self.cleanup.close)
        self.directory = Path(self.cleanup.enter_context(tempfile.TemporaryDirectory()))
        self.settings = self.directory / "ui-settings.json"
        self.cleanup.enter_context(patch.object(verso_backend, "SETTINGS_FILE", self.settings))
        self.cleanup.enter_context(patch.object(verso_backend, "ACCOUNTS_FILE", self.directory / "accounts.json"))
        self.cleanup.enter_context(patch.object(verso_backend, "_MediaWorker", QuietMonitor))
        self.cleanup.enter_context(patch.object(verso_backend.lyrics, "DISCORD_TOKEN", ""))
        self.cleanup.enter_context(patch.object(verso_backend.lyrics, "load_interval", return_value=8))
        self.cleanup.enter_context(patch.object(verso_backend.Backend, "refreshProfile", lambda self: None))
        self.cleanup.enter_context(patch.object(verso_backend.Backend, "_compute_auto_theme", lambda self: None))
        self.backend = verso_backend.Backend()

    def test_original_appearance_is_the_default(self):
        self.assertEqual((self.backend.waveIntensity, self.backend.stretchIntensity,
                          self.backend.reflectionIntensity, self.backend.lightweightMode), (100, 100, 100, False))

    def test_effects_clamp_notify_and_survive_reload(self):
        changes = QSignalSpy(self.backend.settingsChanged)
        self.backend.setWaveIntensity(-15)
        self.backend.setStretchIntensity(195)
        self.backend.setReflectionIntensity(75)
        self.backend.setLightweightMode(True)
        self.assertEqual(changes.count(), 4)
        saved = json.loads(self.settings.read_text(encoding="utf-8"))
        self.assertEqual([saved[key] for key in ("waveIntensity", "stretchIntensity", "reflectionIntensity", "lightweightMode")],
                         [0, 150, 75, True])
        reloaded = verso_backend.Backend()
        self.assertEqual((reloaded.waveIntensity, reloaded.stretchIntensity,
                          reloaded.reflectionIntensity, reloaded.lightweightMode), (0, 150, 75, True))

    def test_invalid_stored_percentages_are_safe(self):
        self.backend._settings.update(waveIntensity="invalid", stretchIntensity=900, reflectionIntensity=None)
        self.assertEqual((self.backend.waveIntensity, self.backend.stretchIntensity, self.backend.reflectionIntensity),
                         (100, 150, 100))


if __name__ == "__main__":
    unittest.main()
