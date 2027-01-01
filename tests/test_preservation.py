"""Integration checks on disposable projects. Never use the developer's Git settings."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
GATE = SCRIPTS / "asep-gate.sh"


class Preservation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        PYTHONDONTWRITEBYTECODE="1")
        for name in ("contracts", "tests", "src", "evals"):
            (self.root / name).mkdir()
        self.test = self.root / "tests/test_bill.py"
        self.test.write_text("def test_fee(): assert True\ndef test_tax(): assert True\n")
        self.test.chmod(0o640)
        self.ui = self.root / "src/Old.tsx"
        self.lock = self.root / ".asep/lock.json"
        self.call("git", "init", "-q")

    def call(self, *args, ok=True):
        p = subprocess.run(args, cwd=self.root, env=self.env, capture_output=True, text=True)
        result = p.stdout + p.stderr
        self.assertEqual(p.returncode == 0, ok, (args, result))
        return result

    def test_owner_hook_and_work_survive_lock_through_unlock(self):
        hook = self.root / ".git/hooks/pre-commit"
        hook.write_bytes(b"#!/bin/sh\necho owner\nexit 0\n")
        hook.chmod(0o750)
        self.call("git", "add", "tests/test_bill.py")
        self.test.write_text(self.test.read_text() + "# local\n")
        (self.root / "notes").write_text("private")

        def work():
            paths = [hook, self.test, self.root / ".git/index", self.root / ".git/config", self.root / "notes"]
            return [(p.read_bytes(), stat.S_IMODE(p.stat().st_mode)) for p in paths] + [
                stat.S_IMODE((self.root / d).stat().st_mode) for d in ("contracts", "tests", "evals")]

        original = work()
        self.assertIn("INCOMPLETE", self.call(GATE, "lock-contracts"))
        self.call(GATE, "lock-verification")
        self.assertEqual(work(), original)
        self.assertFalse((self.root / "evals/candidates").exists())
        self.assertIn("owner", self.call("git", "hook", "run", "pre-commit"))
        self.assertIn("owner", self.call(GATE, "status"))
        self.call(GATE, "verify")
        self.call(GATE, "unlock", "--reason", "approved")
        self.assertEqual(work(), original)
        self.call(GATE, "lock-contracts")
        self.assertIn("re-lock", self.call(GATE, "verify", ok=False))
        self.call(GATE, "lock-verification")
        self.call(GATE, "verify")

    def test_custom_path_no_shadow_hook_or_permission_changes(self):
        self.call("git", "config", "core.hooksPath", ".owner")
        self.assertIn("custom", self.call(GATE, "lock-verification"))
        self.assertFalse((self.root / ".git/hooks/pre-commit").exists())
        self.assertFalse((self.root / ".owner").exists())
        self.assertEqual(stat.S_IMODE(self.test.stat().st_mode), 0o640)
        self.test.chmod(0o600)
        self.assertIn("MODE CHANGED", self.call(GATE, "verify", ok=False))
        self.test.chmod(0o640)
        self.test.write_text("pass")
        before = self.lock.read_bytes()
        self.call(GATE, "lock-verification", ok=False)
        self.assertEqual(before, self.lock.read_bytes())
        self.assertIn("MODIFIED", self.call(GATE, "verify", ok=False))

    def test_uncommitted_project_and_missing_prior_lock(self):
        (self.root / "package.json").write_text("{}")
        self.assertIn("first lock: preserve", self.call(GATE, "status"))
        self.assertFalse(self.lock.parent.exists())
        self.call(GATE, "lock-verification")
        self.assertEqual(stat.S_IMODE(self.test.stat().st_mode), 0o640)
        self.assertFalse((self.root / ".git/hooks/pre-commit").exists())
        self.lock.unlink()
        self.assertIn("Missing prior lock", self.call(GATE, "lock-verification", ok=False))

    def test_committed_app_and_candidate_exception(self):
        self.call("git", "-c", "user.email=test@example.org", "-c", "user.name=Test",
                  "commit", "-qm", "start", "--allow-empty")
        self.call(GATE, "lock-verification")
        self.assertFalse((self.root / ".git/hooks/pre-commit").exists())
        shadow = self.root / "evals/candidates"
        shadow.mkdir()
        (shadow / "new").write_text("shadow")
        self.call(GATE, "verify")
        (self.root / "evals/new").write_text("new")
        self.assertIn("INJECTED", self.call(GATE, "verify", ok=False))

    def test_managed_guard_and_legacy_lock(self):
        self.call(GATE, "lock-verification")
        self.addCleanup((self.root / "tests").chmod, 0o755)
        self.addCleanup((self.root / "evals").chmod, 0o755)
        self.assertFalse(self.test.stat().st_mode & 0o222)
        data = json.loads(self.lock.read_text())
        del data["mode"]
        self.lock.write_text(json.dumps(data))
        self.call(GATE, "lock-verification", "--preserve", ok=False)
        self.call("git", "hook", "run", "pre-commit")
        self.test.chmod(0o640)
        self.test.write_text("pass")
        self.assertIn("MODIFIED", self.call("git", "hook", "run", "pre-commit", ok=False))
        self.call(GATE, "unlock", "--reason", "fixture")

    def test_ui_occurrences_and_strict_audit(self):
        heading = "<h1>🚀 Overview</h1>\n"
        self.ui.write_text(heading)
        self.call(GATE, "lock-contracts", "--preserve")
        self.ui.write_text("\n" + heading)
        self.assertIn("[EXISTING] UI-SMELL-06", self.call(GATE, "verify"))
        self.call(GATE, "verify", "--strict-ui", ok=False)
        self.call(GATE, "audit-ui", ok=False)
        self.ui.write_text(heading * 2)
        self.call(GATE, "lock-verification")
        self.assertIn("UI-SMELL-06", self.call(GATE, "verify", ok=False))
        self.ui.write_text("<h1>Overview</h1>")
        self.call(GATE, "verify")
        self.ui.unlink()
        self.assertIn("coverage", self.call(GATE, "verify", ok=False))

    def test_ui_policy_and_cross_file_warning(self):
        self.ui.write_text("const font = 'Fraunces'")
        self.call(GATE, "lock-verification", "--preserve")
        (self.root / "src/colors.css").write_text("body { color: #c86d51; background: #FBF9F5 }")
        self.assertIn("UI-SMELL-08", self.call(GATE, "verify"))
        self.assertIn("UI-SMELL-08", self.call(GATE, "verify", "--strict-ui", ok=False))
        (self.root / "specs").mkdir()
        (self.root / "specs/04_architecture.md").write_text("allow_ui_emojis: true")
        self.assertIn("allowances", self.call(GATE, "verify", ok=False))

    def test_nested_frontend_and_mode_failure_both_reported(self):
        page = self.root / "packages/shop/Page.tsx"
        page.parent.mkdir(parents=True)
        page.write_text("<h1>Shop</h1>")
        self.call(GATE, "lock-verification", "--preserve")
        page.write_text("<h1>🚀 Shop</h1>")
        self.assertIn("UI-SMELL-06", self.call(GATE, "verify", ok=False))
        self.test.chmod(0o444)
        output = self.call(GATE, "verify", ok=False)
        self.assertIn("MODE CHANGED", output)
        self.assertIn("UI-SMELL-06", output)

    def test_links_are_never_followed_for_lock_writes(self):
        private = self.root / "notes"
        private.write_text("private")
        self.lock.parent.mkdir()
        self.lock.symlink_to(private)
        self.call(GATE, "lock-verification", "--preserve", ok=False)
        self.lock.unlink()
        (self.test.parent / "alias").symlink_to(private)
        self.call(GATE, "lock-verification", "--preserve", ok=False)
        self.assertEqual(private.read_text(), "private")
        self.assertFalse(self.lock.exists())

    def test_preserved_mode_survives_approved_maintenance(self):
        self.call(GATE, "lock-verification", "--preserve")
        args = (sys.executable, SCRIPTS / "maintain_test.py", self.test.relative_to(self.root), "test_tax")
        key = self.call(*args).split("Selection ")[1].splitlines()[0]
        self.call(*args, "--approve", key, "--reason", "fixture", "--suite", sys.executable,
                  "-c", "import runpy; runpy.run_path('tests/test_bill.py')['test_fee']()")
        self.assertEqual(stat.S_IMODE(self.test.stat().st_mode), 0o640)
        self.assertEqual(self.test.read_text(), "def test_fee(): assert True\n")
        self.call(GATE, "verify")
