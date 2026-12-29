import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from scripts import maintain_test as m


class Maintenance(unittest.TestCase):
    def test_exact_and_rollback(self):
        with tempfile.TemporaryDirectory() as temp:
            old = Path.cwd()
            os.chdir(temp)
            try:
                Path("tests").mkdir()
                path = Path("tests/test_x.py")
                keep = "def test_keep(): assert 1 + 1 == 2\n"
                original = "def test_drop(): assert True\n" + keep
                path.write_text(original)
                subprocess.run([str(m.GATE), "lock-verification"], check=True)
                manifest = m.LOCK.read_bytes()
                key, _ = m.prepare(path, "test_drop")
                suite = [sys.executable, "-m", "unittest"]
                with self.assertRaises(ValueError):
                    m.apply(path, "test_keep", key, "fixture", suite)
                with self.assertRaises(subprocess.CalledProcessError):
                    m.apply(path, "test_drop", key, "fixture", [sys.executable, "-c", "exit(1)"])
                self.assertEqual(m.LOCK.read_bytes(), manifest)
                self.assertEqual(path.read_text(), original)
                self.assertFalse(path.stat().st_mode & 0o222)
                real = m.replace

                def fail_lock(file, data):
                    if file == m.LOCK:
                        raise KeyboardInterrupt()
                    real(file, data)

                with patch.object(m, "replace", fail_lock), self.assertRaises(KeyboardInterrupt):
                    m.apply(path, "test_drop", key, "fixture", suite)
                self.assertEqual(path.read_text(), original)
                m.apply(path, "test_drop", key, "fixture",
                        [sys.executable, "-c", "import runpy; runpy.run_path('tests/test_x.py')['test_keep']()"])
                self.assertEqual(path.read_text(), keep)
                self.assertIn("restored", Path(".asep/maintenance.log").read_text())
            finally:
                Path("tests").chmod(0o700)
                os.chdir(old)
