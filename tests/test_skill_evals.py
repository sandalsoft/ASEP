import json
import os
import tempfile
import unittest
from unittest.mock import patch
from scripts.skill_evals import violation, candidates, import_events, connect, events


class Replay(unittest.TestCase):
    def test_boundary(self):
        self.assertIsNone(violation(["failed"] * 2 + ["passed"]))
        self.assertIsNone(violation(["failed"] * 3 + ["escalated"]))
        self.assertEqual(violation(["failed"] * 3 + ["retry"]), "missed-escalation")
        self.assertTrue(violation(["weakened"]))

    def test_promotion(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HOME=home):
            db = connect()
            for project, expected in [("a", "lead"), ("a", "lead"), ("b", "candidate")]:
                data = [json.dumps(dict(source="asep.repair.v1", run="private", case="x", project=project,
                                        attempt=i, action=a)) for i, a in enumerate(["failed"]*3+["retry"], 1)]
                result = import_events(db, data + ["{}", "unknown"])
                self.assertEqual(result["skipped"], 2)
                example, = candidates(events(db))
                self.assertEqual(example["status"], expected)
                self.assertNotIn("private", str(example))
                self.assertTrue(violation(example["observed"]))
                self.assertIsNone(violation(example["expected"]))
            db.close()
