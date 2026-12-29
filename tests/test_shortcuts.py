import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.util.i18n import install_language
from core.config import db
from core.config.key_config import KeyConfig
from gui.shell.shortcuts import parse_shortcut


class ShortcutTests(unittest.TestCase):
    def test_shortcut_normalization_and_reserved_combinations(self):
        self.assertEqual(parse_shortcut("Control+Return"), parse_shortcut("Ctrl+Enter"))
        self.assertEqual(parse_shortcut("Ctrl++"), parse_shortcut("Ctrl+Shift+="))
        self.assertIsNotNone(parse_shortcut("Delete"))
        with self.assertRaises(ValueError):
            parse_shortcut("Ctrl+Ctrl+K")
        with self.assertRaises(ValueError):
            parse_shortcut("A")

    def test_remapping_and_disabled_state_persist_without_changing_settings(self):
        db.close_connection()
        self.addCleanup(db.close_connection)
        with tempfile.TemporaryDirectory() as directory:
            with patch("core.config.db.get_user_data_dir", return_value=Path(directory)):
                db.SqliteKeyValueStore("settings").set_all({"general": {"language": "fr"}})
                config = KeyConfig()
                draft = config.get_all()
                draft["file"]["add_download"] = "Ctrl+Shift+N"
                draft["_disabled"] = ["downloads.pause"]
                config.commit(draft)
                draft["file"]["add_download"] = "Ctrl+K"
                restored = KeyConfig()
                self.assertEqual(restored.get("file", "add_download"), "Ctrl+Shift+N")
                self.assertEqual(restored.get("downloads", "pause"), "")
                self.assertEqual(db.SqliteKeyValueStore("settings").get_all()["general"]["language"], "fr")
                db.close_connection()
