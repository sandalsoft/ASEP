import tempfile
import unittest
from pathlib import Path
from scripts.code_audit import review


class Audit(unittest.TestCase):
    def test_leads_are_read_only(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            src = root / "tests.py"
            example = """def test_empty(): assert True
def test_value(): assert value
def public(x): return internal(x)
def compute(x):
    x = x + 1
    return x * x
def duplicate(x):
    x = x + 1
    return x * x
"""
            src.write_text(example)
            (root / "invalid.py").write_text("def")
            result = review(root)
            self.assertEqual(result["skipped"], ["invalid.py"])
            self.assertEqual(len(result["unverified"]), 3)
            self.assertEqual(src.read_text(), example)
