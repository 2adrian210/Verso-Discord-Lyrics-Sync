"""Exercise the actual emoji accordion with Qt clicks and an entirely offline backend."""
from __future__ import annotations

import base64
import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

from PySide6.QtCore import QObject, Property, Qt, QUrl, Signal, Slot
from PySide6.QtQml import QQmlEngine, QQmlExpression
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


ROOT = Path(__file__).resolve().parents[1]
GIF = "R0lGODlhBAAEAIEAAP///wAAAAAAAAAAACH/C05FVFNDQVBFMi4wAwEAAAAh+QQADAAAACwAAAAABAAEAAAICQABCBxIsCCAgAAh+QQBDAABACwAAAAABAAEAIEA//8AAAAAAAAAAAAICQABCBxIsCCAgAA7"


class FakeBackend(QObject):
    profileChanged = Signal()
    settingsChanged = Signal()
    defaults = {
        "tokenConfigured": True, "activeAccountId": "offline-account-a",
        "availableEmojis": [], "emojiLoading": False, "emojiEnabled": True,
        "selectedEmoji": {"id": "", "name": "🎵", "animated": False},
        "lyricsDelayMs": 0, "interval": 8, "idleEnabled": True, "idleText": "Pausado.",
        "instrumentalEnabled": True, "instrumentalText": "{title} — {artist}",
        "liquidGlassEnabled": False, "lightweightMode": False,
        "waveIntensity": 0, "stretchIntensity": 0, "reflectionIntensity": 0,
        "effectiveTheme": "light",
    }

    def __init__(self):
        super().__init__()
        self.values = dict(self.defaults)
        self.requests = 0
        self.selections = []

    for _name in defaults:
        locals()[_name] = Property("QVariant", lambda self, key=_name: self.values[key],
                                  notify=profileChanged)
    del _name

    def update(self, **values):
        self.values.update(values)
        self.profileChanged.emit()

    @Slot()
    def refreshEmojis(self):
        self.requests += 1
        self.update(emojiLoading=True)

    @Slot(str, str, bool)
    def selectEmoji(self, emoji_id, name, animated):
        self.selections.append((emoji_id, name, animated))
        selected = {"id": emoji_id, "name": name, "animated": animated}
        for row in self.values["availableEmojis"]:
            if isinstance(row, dict) and row.get("id") == emoji_id and row.get("url"):
                selected["url"] = row["url"]
                break
        self.update(selectedEmoji=selected)
        self.settingsChanged.emit()

    @Slot(bool)
    def setEmojiEnabled(self, enabled):
        self.update(emojiEnabled=enabled)
        self.settingsChanged.emit()


class EmojiAccordionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])
        cls.temporary = tempfile.TemporaryDirectory()
        cls.image = Path(cls.temporary.name) / "offline-emoji.gif"
        cls.image.write_bytes(base64.b64decode(GIF))
        cls.image_url = QUrl.fromLocalFile(str(cls.image)).toString()

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.backend = FakeBackend()
        self.view = QQuickView()
        self.view.engine().addImportPath(str(ROOT / "ui" / "vendor"))
        self.view.engine().rootContext().setContextProperty("backend", self.backend)
        self.view.setSource(QUrl.fromLocalFile(str(ROOT / "ui" / "components" / "LyricsPane.qml")))
        self.assertEqual(self.view.status(), QQuickView.Status.Ready,
                         "\n".join(error.toString() for error in self.view.errors()))
        self.root = self.view.rootObject()
        self.view.resize(540, 566)
        self.view.show()
        QTest.qWait(70)

    def tearDown(self):
        self.view.close()
        self.view.deleteLater()
        QTest.qWait(20)

    def find_item(self, name, parent=None):
        parent = self.root if parent is None else parent
        if parent.objectName() == name:
            return parent
        for child in parent.childItems():
            result = self.find_item(name, child)
            if result is not None:
                return result
        return None

    def item(self, name):
        item = self.find_item(name)
        self.assertIsNotNone(item, name)
        return item

    def click(self, name="expandButton"):
        item = self.item(name)
        point = item.mapToScene(item.boundingRect().center()).toPoint()
        QTest.mouseClick(self.view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
        QTest.qWait(20)

    def expression(self, script):
        expression = QQmlExpression(QQmlEngine.contextForObject(self.root), self.root, script)
        result = expression.evaluate()
        self.assertFalse(expression.hasError(), expression.error().toString())
        return result

    def cached(self, emoji_id="local-a", **extra):
        return {"id": emoji_id, "name": "offline_emoji", "animated": True,
                "url": self.image_url, **extra}

    def test_fetch_once_and_fold_while_loading_without_a_retry_loop(self):
        self.assertFalse(self.root.property("discordEmojisExpanded"))
        self.assertEqual(self.backend.requests, 0)
        self.click()
        self.assertTrue(self.root.property("discordEmojisExpanded"))
        self.assertEqual(self.backend.requests, 1)
        self.assertEqual(self.item("discordEmojiEmptyState").property("text"), "Buscando emojis…")
        self.click()
        self.assertFalse(self.root.property("discordEmojisExpanded"))
        self.click()
        self.assertTrue(self.root.property("discordEmojisExpanded"))
        self.assertEqual(self.backend.requests, 1)
        self.backend.update(emojiLoading=False)
        self.backend.settingsChanged.emit()
        QTest.qWait(320)
        self.assertEqual(self.backend.requests, 1)
        self.assertEqual(self.item("discordEmojiEmptyState").property("text"), "Discord não retornou emojis.")
        self.click()
        self.click()
        self.assertEqual(self.backend.requests, 2)

    def test_cached_custom_emoji_selection_keeps_the_image_and_model(self):
        self.backend.update(availableEmojis=[None, {}, {"name": "🎵"}, {"id": "bad", "url": None}, self.cached()])
        self.click()
        QTest.qWait(320)
        self.assertEqual(self.backend.requests, 0)
        self.assertEqual(self.item("discordEmojiGrid").property("count"), 1)
        image = self.item("discordEmojiImage_local-a")
        source = image.property("source")
        self.click("discordEmoji_local-a")
        self.assertEqual(self.backend.selections, [("local-a", "offline_emoji", True)])
        self.assertIs(self.item("discordEmojiImage_local-a"), image)
        self.assertEqual(image.property("source"), source)
        self.click()
        self.assertTrue(self.item("selectedEmojiPreview").property("visible"))

    def test_account_change_closes_and_replaces_previous_cache(self):
        self.backend.update(availableEmojis=[self.cached()])
        self.click()
        QTest.qWait(320)
        self.backend.update(activeAccountId="offline-account-b", availableEmojis=[self.cached("local-b")],
                            selectedEmoji={"id": "", "name": "💜", "animated": False})
        QTest.qWait(320)
        self.assertFalse(self.root.property("discordEmojisExpanded"))
        self.assertFalse(self.item("discordEmojiGrid").property("interactive"))
        self.click()
        QTest.qWait(320)
        self.assertEqual(self.backend.requests, 0)
        self.assertEqual(self.item("discordEmojiGrid").property("count"), 1)
        self.assertIsNone(self.find_item("discordEmoji_local-a"))
        self.click("discordEmoji_local-b")
        self.assertEqual(self.backend.selections[-1][0], "local-b")
        self.backend.update(tokenConfigured=False, activeAccountId="", availableEmojis=[self.cached("stale")])
        self.assertFalse(self.root.property("discordEmojisExpanded"))
        self.assertEqual(self.item("discordEmojiGrid").property("count"), 0)

    def test_gif_pauses_for_fold_hidden_pane_and_inactive_rendering(self):
        self.backend.update(availableEmojis=[self.cached()])
        self.click()
        QTest.qWait(350)
        image = self.item("discordEmojiImage_local-a")
        self.assertTrue(image.property("playing"))
        self.click()
        self.assertFalse(image.property("playing"))
        self.click()
        QTest.qWait(320)
        self.assertTrue(image.property("playing"))
        self.expression("AppTheme.renderActive = false")
        self.assertFalse(image.property("playing"))
        self.expression("AppTheme.renderActive = true")
        self.assertTrue(image.property("playing"))
        self.root.setVisible(False)
        self.assertFalse(image.property("playing"))
        self.root.setVisible(True)
        self.assertTrue(image.property("playing"))

    def test_offline_disabled_and_malformed_models_are_safe(self):
        self.backend.update(tokenConfigured=False, activeAccountId="", availableEmojis=None)
        self.click()
        self.assertEqual(self.backend.requests, 0)
        self.backend.update(tokenConfigured=True, activeAccountId="offline-account-b", availableEmojis="invalid", emojiEnabled=False)
        self.click()
        self.assertEqual(self.backend.requests, 0)
        self.assertEqual(self.item("discordEmojiGrid").property("count"), 0)
        self.backend.setEmojiEnabled(True)
        self.assertEqual(self.backend.requests, 1)
        self.backend.settingsChanged.emit()
        self.assertEqual(self.backend.requests, 1)
        self.backend.update(lightweightMode=True)
        self.click()
        self.assertEqual(self.item("discordEmojiReveal").property("height"), 0)

    def test_scroll_grid_is_interactive_only_while_expanded_and_supports_keyboard(self):
        self.backend.update(availableEmojis=[self.cached("local-" + str(index)) for index in range(40)])
        self.item("expandButton").forceActiveFocus()
        QTest.keyClick(self.view, Qt.Key.Key_Space)
        QTest.qWait(320)
        self.assertTrue(self.root.property("discordEmojisExpanded"))
        self.assertTrue(self.item("discordEmojiGrid").property("interactive"))
        self.assertLessEqual(self.item("discordEmojiGrid").property("height"), 138)
        QTest.keyClick(self.view, Qt.Key.Key_Space)
        self.assertFalse(self.root.property("discordEmojisExpanded"))
        self.assertFalse(self.item("discordEmojiGrid").property("interactive"))
        self.assertEqual(self.backend.requests, 0)


if __name__ == "__main__":
    unittest.main()
