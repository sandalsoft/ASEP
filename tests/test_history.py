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
