#!/usr/bin/env python3
"""
Zero-dependency automated validation & test suite for the ASEP Agent Skills repository.
Uses PyYAML if installed, otherwise falls back to strict stdlib frontmatter/YAML checks.
Verifies:
1. README.md exists and includes a GitHub-native Mermaid diagram.
2. Agent Skills open-standard compliance (SKILL.md frontmatter, name regex, directory match).
3. Presence and structure of references/ and tests/test_cases.yaml for every skill.
4. No accidental tabs or empty files in YAML assets.
"""

import re
import sys
from pathlib import Path

try:
    import yaml  # type: ignore
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
README_PATH = REPO_ROOT / "README.md"

NAME_REGEX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FRONTMATTER_REGEX = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)

EXPECTED_SKILLS = {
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

    if errors:
        print(f"\nValidation FAILED with {len(errors)} error(s).")
        sys.exit(1)
    print("\nAll ASEP skill validations PASSED!")

if __name__ == "__main__":
    validate()
