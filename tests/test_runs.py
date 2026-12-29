import os
import sys
import tempfile
import unittest
from unittest.mock import patch
from scripts.runs import connect, events, record, report, measure


class Journal(unittest.TestCase):
    def test_overlap(self):
        row = dict(tool="test", seconds=10, start=1, waiting=True, peak_bytes=None)
        result = report([dict(row, worker=w) for w in "ab"] +
                        [dict(row, worker="c", waiting=False)])
        self.assertEqual((result["agent_wait_s"], result["elapsed_wait_s"]), (20, 10))
        self.assertIsNone(result["tools"][0]["peak_child_bytes"])

    def test_local(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HOME=home):
            db = connect()
            for project in ["one", "one", "two"]:
                with patch("scripts.runs.Path.cwd", return_value=project):
                    record(db, "private-run", "private-case", 1, "failed")
            self.assertEqual(len(events(db)), 2)
            self.assertNotIn("private", str(events(db)))
            db.close()
        self.assertEqual(measure([sys.executable, "-c", "exit(7)"])[0], 7)
