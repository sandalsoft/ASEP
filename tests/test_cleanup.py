from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch
from scripts.pr_cleanup import review, close


class Backlog(unittest.TestCase):
    @patch("scripts.pr_cleanup.gh")
    def test_review(self, gh):
        now = datetime.now(timezone.utc)
        old = (now - timedelta(days=14)).isoformat()
        stale = dict(number=7, headRefOid="abc", updatedAt=old, state="OPEN", isDraft=False)
        recent = dict(stale, updatedAt=(now - timedelta(days=6)).isoformat())
        self.assertFalse(review([], now))
        self.assertEqual(review([stale, recent, dict(stale, isDraft=True)], now), [stale])
        for item in (recent, dict(stale, headRefOid="other"), dict(stale, state="CLOSED")):
            gh.reset_mock()
            gh.return_value = json.dumps(item)
            self.assertIn("Skipped", close("a/b", 7, "abc", old, "duplicate of #3", now))
            gh.assert_called_once()
        gh.return_value = json.dumps(stale)
        close("a/b", 7, "abc", old, "Fixed in #5", now)
        self.assertEqual(gh.call_args.args[:3], ("pr", "close", 7))
