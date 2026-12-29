import tempfile
import unittest
from pathlib import Path
from scripts.history import proposal, save


class History(unittest.TestCase):
    def test_policy(self):
        self.assertFalse(proposal("Claude", {"cleanupPeriodDays": 365}))
        data = {"general": {"sessionRetention": {"maxCount": 10}}}
        self.assertIn("maxCount", proposal("Gemini", data))
        self.assertFalse(proposal("Gemini", data))
        with self.assertRaises(ValueError):
            proposal("Gemini", {"general": {"sessionRetention": {"maxAge": "?"}}})

    def test_backup_and_concurrent_edit(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "settings"
            p.write_bytes(b'{}')
            data = {}
            self.assertTrue(proposal("Claude", data))
            save(p, b'{}', data)
            self.assertEqual(next(p.parent.glob(".retention-*")).read_bytes(), b'{}')
            with self.assertRaises(ValueError):
                save(p, b'{}', {})

    def test_terminal_consent(self):
        import io
        from unittest.mock import patch
        from scripts import history

        # A terminal is not seekable. Reading and writing it as r+ fails.
        for answer, expected in [("no\n", False), ("", False), ("yes\n", True)]:
            with self.subTest(answer=answer), tempfile.TemporaryDirectory() as home:
                root = Path(home)
                (root / ".claude").mkdir()
                settings = root / ".claude/settings.json"
                settings.write_text('{"model":"demo"}')
                terminal = io.StringIO(answer)
                with patch.object(history, "open", return_value=terminal, create=True) as reader, \
                     patch.object(history.Path, "home", return_value=root), \
                     patch.object(history.shutil, "which", return_value=None), \
                     patch.dict(history.os.environ, {"CLAUDE_CONFIG_DIR": ""}), \
                     patch.object(history.sys, "argv", ["history.py", "--ask"]), \
                     patch.object(history.sys.stdout, "isatty", return_value=True):
                    history.main()
                    reader.assert_called_once_with("/dev/tty", "r", encoding="utf-8")
                data = history.json.loads(settings.read_text())
                self.assertEqual(data.get("cleanupPeriodDays"), 184 if expected else None)
                self.assertEqual(data["model"], "demo")
