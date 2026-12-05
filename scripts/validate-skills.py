#!/usr/bin/env python3
"""
Zero-dependency automated validation & end-to-end smoke test suite for the ASEP repository.
Uses PyYAML if installed, otherwise falls back to strict stdlib frontmatter/YAML checks.
Verifies:
1. README.md exists and includes a GitHub-native Mermaid diagram.
2. Agent Skills open-standard compliance for all 8 skills (asep-orchestrator + 7 specialists).
3. Presence and structure of references/ and tests/test_cases.yaml for every skill.
4. End-to-end functional smoke tests of scripts/asep-gate.sh (lock, verify, tamper detection,
   evals/candidates exclusion, unlock) and scripts/asep-triage.py (--init, --once, PII scrubbing).
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import yaml  # type: ignore
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
SCRIPTS_DIR = REPO_ROOT / "scripts"
README_PATH = REPO_ROOT / "README.md"
GATE_SCRIPT = SCRIPTS_DIR / "asep-gate.sh"
TRIAGE_SCRIPT = SCRIPTS_DIR / "asep-triage.py"

NAME_REGEX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FRONTMATTER_REGEX = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)

EXPECTED_SKILLS = {
    "asep-orchestrator",
    "socratic-interviewer",
    "ears-compiler",
    "constraint-auditor",
    "contract-synthesizer",
    "cleanroom-adversary",
    "dag-planner",
    "telemetry-triager",
}


def parse_simple_frontmatter(raw: str) -> dict:
    if HAS_YAML:
        return yaml.safe_load(raw) or {}
    parsed = {}
    for line in raw.splitlines():
        if not line.strip() or line.startswith(" ") or line.startswith("#"):
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            parsed[k.strip()] = v.strip().strip('"').strip("'")
    return parsed


def fail(msg: str, errors: list):
    errors.append(msg)
    print(f"  [FAIL] {msg}")


def smoke_test_automation(errors: list) -> None:
    print("4. Smoke-testing automated scripts (asep-gate.sh & asep-triage.py)...")
    if not GATE_SCRIPT.exists():
        fail("scripts/asep-gate.sh is missing.", errors)
        return
    if not TRIAGE_SCRIPT.exists():
        fail("scripts/asep-triage.py is missing.", errors)
        return

    with tempfile.TemporaryDirectory() as tmp:
        proj = Path(tmp)
        (proj / "contracts").mkdir()
        (proj / "tests").mkdir()
        (proj / "evals" / "datasets").mkdir(parents=True)
        (proj / "specs").mkdir()
        (proj / "logs").mkdir()

        contract_file = proj / "contracts" / "schemas.py"
        test_file = proj / "tests" / "test_split.py"
        eval_file = proj / "evals" / "datasets" / "golden.jsonl"
        contract_file.write_text("class Receipt: ...\n", encoding="utf-8")
        test_file.write_text("def test_penny_split(): assert True\n", encoding="utf-8")
        eval_file.write_text('{"id": "E1"}\n', encoding="utf-8")

        try:
            # 1. Lock contracts + verification
            subprocess.run([str(GATE_SCRIPT), "lock-contracts", "--project", str(proj)], check=True, capture_output=True)
            subprocess.run([str(GATE_SCRIPT), "lock-verification", "--project", str(proj)], check=True, capture_output=True)
            subprocess.run([str(GATE_SCRIPT), "verify", "--project", str(proj)], check=True, capture_output=True)

            # 2. Ensure Stage 8 shadow eval harvesting into evals/candidates/ does NOT trip clean-room lock
            subprocess.run(
                [sys.executable, str(TRIAGE_SCRIPT), "--init", "--project", str(proj), "--latency-ceiling-ms", "500"],
                check=True,
                capture_output=True,
            )
            trace_file = proj / "logs" / "otel-traces.jsonl"
            trace_file.write_text(
                json.dumps({"span": "extract", "latency_ms": 1200, "api_key": "sk-secret", "utterance": "receipt"}) + "\n",
                encoding="utf-8",
            )
            subprocess.run([sys.executable, str(TRIAGE_SCRIPT), "--once", "--project", str(proj)], check=True, capture_output=True)

            candidates = (proj / "evals" / "candidates" / "shadow_candidates.jsonl").read_text(encoding="utf-8")
            if "[REDACTED]" not in candidates or "sk-secret" in candidates:
                fail("asep-triage.py failed to scrub PII from shadow eval candidates.", errors)

            # Verify lock still passes after shadow candidates were written
            subprocess.run([str(GATE_SCRIPT), "verify", "--project", str(proj)], check=True, capture_output=True)

            # 3. Simulate bypass of chmod (+w) & tamper with test file -> verify MUST fail
            test_file.chmod(0o644)
            test_file.write_text("def test_penny_split(): pass  # weakened!\n", encoding="utf-8")
            tamper_res = subprocess.run([str(GATE_SCRIPT), "verify", "--project", str(proj)], capture_output=True)
            if tamper_res.returncode == 0:
                fail("asep-gate.sh verify failed to detect SHA-256 tamper after chmod bypass.", errors)

            # 4. Unlock with audit reason so TemporaryDirectory cleanup succeeds cleanly
            subprocess.run(
                [str(GATE_SCRIPT), "unlock", "--project", str(proj), "--reason", "TICKET-SMOKE-01"],
                check=True,
                capture_output=True,
            )

            # 5. Smoke-test root POSIX sh installer (install.sh) against local repo clone
            install_script = REPO_ROOT / "install.sh"
            if not install_script.exists():
                fail("install.sh is missing at repository root.", errors)
            else:
                fake_home = proj / "fake_home"
                fake_home.mkdir()
                (fake_home / ".claude").mkdir()
                new_app = proj / "demo-app"
                env = dict(**os.environ)
                env["HOME"] = str(fake_home)
                env["ASEP_HOME"] = str(fake_home / ".asep")
                env["ASEP_REPO_URL"] = str(REPO_ROOT)
                env["ASEP_BRANCH"] = "master"
                subprocess.run(
                    ["/bin/sh", str(install_script), str(new_app)],
                    check=True,
                    capture_output=True,
                    env=env,
                )
                if not (fake_home / ".claude" / "skills" / "asep-orchestrator").is_symlink():
                    fail("install.sh failed to symlink skills into ~/.claude/skills.", errors)
                if not (fake_home / ".local" / "bin" / "asep-gate").is_symlink():
                    fail("install.sh failed to symlink asep-gate into ~/.local/bin.", errors)
                if not (new_app / ".git").is_dir():
                    fail("install.sh failed to git-init optional target project.", errors)

            print("  [PASS] install.sh (/bin/sh), asep-gate.sh, & asep-triage.py smoke tests passed.")
        except subprocess.CalledProcessError as exc:
            stderr = exc.stderr.decode("utf-8", errors="replace") if exc.stderr else str(exc)
            fail(f"Automation smoke test command failed: {stderr.strip()}", errors)
            # Best-effort restore permissions so tempdir cleanup does not fail
            subprocess.run([str(GATE_SCRIPT), "unlock", "--project", str(proj), "--reason", "cleanup"], capture_output=True)


def validate():
    errors = []

    print("1. Checking README.md & GitHub-native Mermaid diagram...")
    if not README_PATH.exists():
        fail("README.md is missing.", errors)
    else:
        readme_text = README_PATH.read_text(encoding="utf-8")
        if "```mermaid" not in readme_text or "flowchart TD" not in readme_text:
            fail("README.md missing valid ```mermaid flowchart diagram.", errors)
        else:
            print("  [PASS] README.md exists and contains Mermaid diagram.")

    print("2. Checking skills directory...")
    found_skills = {p.name for p in SKILLS_DIR.iterdir() if p.is_dir()}
    missing = EXPECTED_SKILLS - found_skills
    if missing:
        fail(f"Missing expected skills: {sorted(missing)}", errors)

    for skill_dir in sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir()):
        skill_name = skill_dir.name
        print(f"3. Validating skill: {skill_name}")

        if not NAME_REGEX.match(skill_name):
            fail(f"{skill_name}: directory name violates Agent Skills lowercase-hyphen regex.", errors)

        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            fail(f"{skill_name}: missing SKILL.md.", errors)
            continue

        text = skill_md.read_text(encoding="utf-8")
        match = FRONTMATTER_REGEX.match(text)
        if not match:
            fail(f"{skill_name}: SKILL.md missing valid YAML frontmatter.", errors)
            continue

        fm = parse_simple_frontmatter(match.group(1))
        if fm.get("name") != skill_name:
            fail(f"{skill_name}: frontmatter name '{fm.get('name')}' != directory name.", errors)
        if not fm.get("description") or len(str(fm.get("description"))) < 20:
            fail(f"{skill_name}: frontmatter description missing or too short.", errors)

        ref_files = list((skill_dir / "references").glob("*")) if (skill_dir / "references").exists() else []
        if not ref_files:
            fail(f"{skill_name}: missing references/ assets.", errors)

        test_file = skill_dir / "tests" / "test_cases.yaml"
        if not test_file.exists():
            fail(f"{skill_name}: missing tests/test_cases.yaml.", errors)
            continue

        yaml_files = list((skill_dir / "references").glob("*.yaml")) + [test_file]
        for yf in yaml_files:
            raw_yaml = yf.read_text(encoding="utf-8")
            if not raw_yaml.strip():
                fail(f"{yf.relative_to(REPO_ROOT)}: YAML file is empty.", errors)
            if "\t" in raw_yaml:
                fail(f"{yf.relative_to(REPO_ROOT)}: YAML contains tab characters.", errors)
            if HAS_YAML:
                try:
                    yaml.safe_load(raw_yaml)
                except Exception as exc:
                    fail(f"{yf.relative_to(REPO_ROOT)}: invalid YAML: {exc}", errors)

        test_text = test_file.read_text(encoding="utf-8")
        case_ids = re.findall(r"^\s*-\s+id:\s+(\S+)", test_text, re.MULTILINE)
        if not case_ids:
            fail(f"{skill_name}: test_cases.yaml contains no test case IDs.", errors)
        else:
            print(f"  [PASS] {skill_name}: frontmatter valid, {len(ref_files)} reference(s), {len(case_ids)} test case(s) {case_ids}.")

    smoke_test_automation(errors)

    if errors:
        print(f"\nValidation FAILED with {len(errors)} error(s).")
        sys.exit(1)
    print("\nAll ASEP skill & automation validations PASSED!")


if __name__ == "__main__":
    validate()
