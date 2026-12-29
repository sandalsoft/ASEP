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
import shutil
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
UI_AUDIT_SCRIPT = SCRIPTS_DIR / "asep-ui-audit.py"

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
    print("4. Smoke-testing automated scripts (asep-gate.sh, asep-ui-audit.py & asep-triage.py)...")
    if not GATE_SCRIPT.exists():
        fail("scripts/asep-gate.sh is missing.", errors)
        return
    if not TRIAGE_SCRIPT.exists():
        fail("scripts/asep-triage.py is missing.", errors)
        return
    if not UI_AUDIT_SCRIPT.exists():
        fail("scripts/asep-ui-audit.py is missing.", errors)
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
            # 1. Lock contracts + verification (headless project -> UI audit auto-skips cleanly)
            subprocess.run([str(GATE_SCRIPT), "lock-contracts", "--project", str(proj)], check=True, capture_output=True)
            subprocess.run([str(GATE_SCRIPT), "lock-verification", "--project", str(proj)], check=True, capture_output=True)
            subprocess.run([str(GATE_SCRIPT), "verify", "--project", str(proj)], check=True, capture_output=True)

            # 1b. Smoke-test UI Anti-Slop Scanner across all 8 canonical LLM UI smells + gate blocking
            (proj / "src").mkdir()
            slop_tsx = proj / "src" / "Dashboard.tsx"
            slop_tsx.write_text(
                """export function Dashboard() {
  return (
    <div style={{ background: "#FBF9F5", fontFamily: "Fraunces, JetBrains Mono", color: "#c86d51" }}>
      <div className="blur-3xl bg-indigo-500 from-indigo-500 to-purple-600" />
      <span className="font-mono uppercase tracking-widest">01 // OVERVIEW — ACTIVE</span>
      <h1>🚀 Supercharge Your Team Velocity</h1>
      <p>It's not just a receipt splitter — it's your personal command center.</p>
      <p>100% Client-Side WebAssembly Processing</p>
      <div><span className="animate-ping" /><span>SYSTEM READY</span></div>
      <div className="rounded-xl border shadow-sm">
        <div className="rounded-xl border shadow-sm">
          <div className="rounded-xl border shadow-sm">Nested</div>
        </div>
      </div>
    </div>
  );
}
""",
                encoding="utf-8",
            )
            ui_json_res = subprocess.run(
                [sys.executable, str(UI_AUDIT_SCRIPT), "--project", str(proj), "--strict", "--json"],
                capture_output=True,
                text=True,
            )
            if ui_json_res.returncode == 0:
                fail("asep-ui-audit.py failed to return non-zero on blatant LLM UI slop.", errors)
            else:
                ui_report = json.loads(ui_json_res.stdout)
                detected_rules = {item["rule_id"] for item in ui_report.get("findings", [])}
                expected_rules = {f"UI-SMELL-0{i}" for i in range(1, 9)}
                missing_rules = expected_rules - detected_rules
                if missing_rules:
                    fail(f"asep-ui-audit.py missed expected UI smell rule(s): {sorted(missing_rules)}", errors)

            # Ensure `asep-gate.sh verify` ALSO blocks Stage 7 when UI smells are present
            bad_ui = slop_tsx.read_text()
            gate_slop_res = subprocess.run([str(GATE_SCRIPT), "verify", "--project", str(proj)], capture_output=True)
            if gate_slop_res.returncode == 0:
                fail("asep-gate.sh verify failed to block Stage 7 when UI smells existed in src/.", errors)

            # Replace with clean, human-grade, motivated UI -> both asep-ui-audit --strict and asep-gate verify MUST pass
            slop_tsx.write_text(
                """export function Dashboard({ syncingCount }: { syncingCount: number }) {
  return (
    <main className="max-w-4xl mx-auto py-8 px-6 text-slate-900 bg-white">
      <header className="flex items-baseline justify-between border-b border-slate-200 pb-4">
        <h1 className="text-xl font-semibold">Dinner Receipts</h1>
        {syncingCount > 0 && <span className="text-sm text-amber-700">Syncing {syncingCount} receipts…</span>}
      </header>
      <section className="mt-6">
        <button type="button" className="bg-slate-900 text-white px-4 py-2 rounded-md">
          Add Receipt
        </button>
      </section>
    </main>
  );
}
""",
                encoding="utf-8",
            )
            subprocess.run(
                [sys.executable, str(UI_AUDIT_SCRIPT), "--project", str(proj), "--strict"],
                check=True,
                capture_output=True,
            )
            subprocess.run([str(GATE_SCRIPT), "verify", "--project", str(proj)], check=True, capture_output=True)

            # Verify intentional brand_accent escape hatch in specs/04_architecture.md suppresses false positives
            (proj / "specs" / "04_architecture.md").write_text("brand_accent: \"#6366f1\"\n", encoding="utf-8")
            (proj / "src" / "theme.css").write_text(":root { --accent: #6366f1; }\n", encoding="utf-8")
            subprocess.run(
                [sys.executable, str(UI_AUDIT_SCRIPT), "--project", str(proj), "--strict"],
                check=True,
                capture_output=True,
            )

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

            # 5. Smoke-test root POSIX sh installer (install.sh) + asep-approve against working tree
            install_script = REPO_ROOT / "install.sh"
            approve_script = SCRIPTS_DIR / "approve-skills.py"
            if not install_script.exists() or not approve_script.exists():
                fail("install.sh or scripts/approve-skills.py is missing.", errors)
            else:
                upstream = proj / "upstream_asep"
                upstream.mkdir()
                shutil.copy2(install_script, upstream / "install.sh")
                shutil.copy2(README_PATH, upstream / "README.md")
                shutil.copytree(SCRIPTS_DIR, upstream / "scripts")
                shutil.copytree(SKILLS_DIR, upstream / "skills")
                subprocess.run(["git", "init", "-q", "-b", "master"], cwd=str(upstream), check=True, capture_output=True)
                subprocess.run(["git", "config", "user.email", "test@asep.local"], cwd=str(upstream), check=True, capture_output=True)
                subprocess.run(["git", "config", "user.name", "ASEP Smoke Test"], cwd=str(upstream), check=True, capture_output=True)
                subprocess.run(["git", "add", "."], cwd=str(upstream), check=True, capture_output=True)
                subprocess.run(["git", "commit", "-q", "-m", "working-tree snapshot"], cwd=str(upstream), check=True, capture_output=True)
                commit_1 = subprocess.run(
                    ["git", "rev-parse", "--short", "HEAD"], cwd=str(upstream), check=True, capture_output=True, text=True
                ).stdout.strip()

                # Second commit touching only socratic-interviewer to verify distinct per-skill commit stamping
                si_skill_path = upstream / "skills" / "socratic-interviewer" / "SKILL.md"
                si_skill_path.write_text(si_skill_path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
                subprocess.run(["git", "add", "skills/socratic-interviewer/SKILL.md"], cwd=str(upstream), check=True, capture_output=True)
                subprocess.run(["git", "commit", "-q", "-m", "touch socratic-interviewer"], cwd=str(upstream), check=True, capture_output=True)
                commit_2 = subprocess.run(
                    ["git", "rev-parse", "--short", "HEAD"], cwd=str(upstream), check=True, capture_output=True, text=True
                ).stdout.strip()

                fake_home = proj / "fake_home"
                fake_home.mkdir()
                (fake_home / ".claude").mkdir()
                (fake_home / ".gemini" / "antigravity-cli").mkdir(parents=True)
                (fake_home / ".codex").mkdir()
                # Seed pre-existing user settings to prove non-destructive merge + surgical --revoke
                (fake_home / ".claude" / "settings.json").write_text(
                    json.dumps({"model": "sonnet", "permissions": {"allow": ["Bash(npm test *)"]}}),
                    encoding="utf-8",
                )
                (fake_home / ".gemini" / "antigravity-cli" / "settings.json").write_text(
                    json.dumps({"agentMode": "auto", "permissions": {"allow": ["command(git)"]}}),
                    encoding="utf-8",
                )

                env = dict(**os.environ)
                env["ASEP_BIN_DIR"] = str(fake_home / ".local/bin")
                env["HOME"] = str(fake_home)
                env["ASEP_HOME"] = str(fake_home / ".asep")
                env["ASEP_REPO_URL"] = str(upstream)
                env["ASEP_BRANCH"] = "master"

                install_res = subprocess.run(
                    ["/bin/sh", str(install_script), "--approve"],
                    check=True,
                    capture_output=True,
                    env=env,
                )
                install_out = install_res.stdout.decode("utf-8", errors="replace")
                if "Pre-Approve ASEP Skills" not in install_out or "socratic-interviewer" not in install_out or "asep-ui-audit" not in install_out:
                    fail("install.sh --approve did not display the transparent skill & UI-audit approval manifest.", errors)

                claude_skill_dir = fake_home / ".claude" / "skills" / "asep-orchestrator"
                claude_si_dir = fake_home / ".claude" / "skills" / "socratic-interviewer"
                agy_skill_dir = fake_home / ".gemini" / "config" / "skills" / "asep-orchestrator"
                if not claude_skill_dir.is_dir() or claude_skill_dir.is_symlink() or not (claude_skill_dir / ".asep-managed").exists():
                    fail("install.sh failed to copy .asep-managed skills into ~/.claude/skills.", errors)
                if not (agy_skill_dir / "SKILL.md").exists():
                    fail("install.sh failed to copy skills into ~/.gemini/config/skills for Antigravity.", errors)

                # Verify copy-time repo commit and per-skill commit stamping in both .asep-managed and SKILL.md frontmatter
                orch_managed = (claude_skill_dir / ".asep-managed").read_text(encoding="utf-8")
                orch_skill_md = (claude_skill_dir / "SKILL.md").read_text(encoding="utf-8")
                si_managed = (claude_si_dir / ".asep-managed").read_text(encoding="utf-8")
                si_skill_md = (claude_si_dir / "SKILL.md").read_text(encoding="utf-8")
                if f"commit: {commit_2}" not in orch_managed or f"skill_commit: {commit_1}" not in orch_managed:
                    fail(f"link-skills.sh failed to stamp repo/skill commit into asep-orchestrator/.asep-managed: {orch_managed}", errors)
                if f'commit: "{commit_2}"' not in orch_skill_md or f'skill_commit: "{commit_1}"' not in orch_skill_md:
                    fail("link-skills.sh failed to stamp repo/skill commit into asep-orchestrator/SKILL.md metadata.", errors)
                if f"commit: {commit_2}" not in si_managed or f"skill_commit: {commit_2}" not in si_managed:
                    fail(f"link-skills.sh failed to stamp repo/skill commit into socratic-interviewer/.asep-managed: {si_managed}", errors)
                if f'commit: "{commit_2}"' not in si_skill_md or f'skill_commit: "{commit_2}"' not in si_skill_md:
                    fail("link-skills.sh failed to stamp repo/skill commit into socratic-interviewer/SKILL.md metadata.", errors)

                for bin_name in ("asep-gate", "asep-triage", "asep-ui-audit", "asep-approve"):
                    if not (fake_home / ".local" / "bin" / bin_name).is_symlink():
                        fail(f"install.sh failed to symlink {bin_name} into ~/.local/bin.", errors)

                command = [str(fake_home / ".local/bin/asep-gate"), "verify", "--project", str(proj)]
                subprocess.run([str(GATE_SCRIPT), "lock-verification", "--project", str(proj)], check=True, capture_output=True)
                try:
                    subprocess.run(command, check=True, capture_output=True)
                    slop_tsx.write_text(bad_ui)
                    if subprocess.run(command, capture_output=True).returncode == 0:
                        fail("Installed gate skipped UI audit", errors)
                    slop_tsx.write_text("export const app = 1")
                    scanner = fake_home / ".asep/scripts/asep-ui-audit.py"
                    scanner.rename(scanner.with_suffix(".hidden"))
                    if subprocess.run(command, capture_output=True).returncode == 0:
                        fail("Missing scanner allowed verification", errors)
                    scanner.with_suffix(".hidden").rename(scanner)
                finally:
                    subprocess.run([str(GATE_SCRIPT), "unlock", "--project", str(proj), "--reason", "smoke"], check=True, capture_output=True)
                subprocess.run(["git", "commit", "--allow-empty", "-qm", "upgrade"], cwd=upstream, check=True)
                upgrade = ["/bin/sh", str(install_script), "--no-approve"]
                subprocess.run(upgrade, env=env, check=True, capture_output=True)
                latest = subprocess.check_output(["git","rev-parse","--short","HEAD"], cwd=upstream, text=True).strip()
                stamp = (claude_skill_dir / ".asep-managed").read_text()
                if f"commit: {latest}" not in stamp or f"skill_commit: {commit_1}" not in stamp:
                    fail("Incorrect upgrade metadata", errors)
                with (fake_home / ".asep/README.md").open("a") as dirty:
                    dirty.write("local")
                if subprocess.run(upgrade, env=env, capture_output=True).returncode == 0:
                    fail("Installed an unverified dirty checkout", errors)

                claude_cfg = json.loads((fake_home / ".claude" / "settings.json").read_text(encoding="utf-8"))
                claude_allow = claude_cfg.get("permissions", {}).get("allow", [])
                if (
                    claude_cfg.get("model") != "sonnet"
                    or "Bash(npm test *)" not in claude_allow
                    or "Skill(socratic-interviewer)" not in claude_allow
                    or "Bash(asep-ui-audit *)" not in claude_allow
                ):
                    fail("approve-skills.py failed to merge Claude Code rules while preserving user settings.", errors)

                agy_cfg = json.loads((fake_home / ".gemini" / "antigravity-cli" / "settings.json").read_text(encoding="utf-8"))
                agy_allow = agy_cfg.get("permissions", {}).get("allow", [])
                if (
                    agy_cfg.get("agentMode") != "auto"
                    or "command(git)" not in agy_allow
                    or "command(asep-gate)" not in agy_allow
                    or "command(asep-ui-audit)" not in agy_allow
                ):
                    fail("approve-skills.py failed to merge Antigravity CLI rules while preserving user settings.", errors)

                if not (fake_home / ".gemini" / "policies" / "asep-skills.toml").exists():
                    fail("approve-skills.py failed to write Gemini CLI policy ~/.gemini/policies/asep-skills.toml.", errors)
                if not (fake_home / ".codex" / "rules" / "asep.rules").exists():
                    fail("approve-skills.py failed to write Codex rules ~/.codex/rules/asep.rules.", errors)

                # Verify --revoke removes only ASEP rules and preserves user settings
                subprocess.run(
                    ["/bin/sh", str(install_script), "--revoke"],
                    check=True,
                    capture_output=True,
                    env=env,
                )
                claude_after = json.loads((fake_home / ".claude" / "settings.json").read_text(encoding="utf-8"))
                if claude_after != {"model": "sonnet", "permissions": {"allow": ["Bash(npm test *)"]}}:
                    fail(f"install.sh --revoke did not cleanly restore Claude settings: {claude_after}", errors)
                agy_after = json.loads((fake_home / ".gemini" / "antigravity-cli" / "settings.json").read_text(encoding="utf-8"))
                if agy_after != {"agentMode": "auto", "permissions": {"allow": ["command(git)"]}}:
                    fail(f"install.sh --revoke did not cleanly restore Antigravity settings: {agy_after}", errors)
                if (fake_home / ".gemini" / "policies" / "asep-skills.toml").exists() or (fake_home / ".codex" / "rules" / "asep.rules").exists():
                    fail("install.sh --revoke failed to delete managed Gemini/Codex policy files.", errors)

            print("  [PASS] install.sh (/bin/sh), asep-approve, asep-gate.sh, asep-ui-audit.py & asep-triage.py smoke tests passed.")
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
    flags = ["-S"] if sys.flags.no_site else []
    if subprocess.run([sys.executable, *flags, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=REPO_ROOT).returncode:
        fail("Repository regression tests failed.", errors)

    if errors:
        print(f"\nValidation FAILED with {len(errors)} error(s).")
        sys.exit(1)
    print("\nAll ASEP skill & automation validations PASSED!")


if __name__ == "__main__":
    validate()
