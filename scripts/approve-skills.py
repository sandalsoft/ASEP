#!/usr/bin/env python3
"""
ASEP Skill & Helper Pre-Approval Utility (`asep-approve`)

Displays a human-readable manifest of ASEP's 8 read-only markdown skills and
3 repository-local helper scripts (`asep-gate`, `asep-triage`, `asep-ui-audit`), asks for explicit
consent (or runs via `--approve` / `--revoke`), and non-destructively merges
scoped allow rules into detected LLM harness configurations:
  - Claude Code:     ~/.claude/settings.json
  - Antigravity CLI: ~/.gemini/antigravity-cli/settings.json
  - Gemini CLI:      ~/.gemini/policies/asep-skills.toml
  - Codex CLI:       ~/.codex/rules/asep.rules
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

SKILL_DESCRIPTIONS: List[Tuple[str, str]] = [
    ("asep-orchestrator", "Drives Stages 1–8 end-to-end from a plain-English idea"),
    ("socratic-interviewer", "Asks jargon-free product questions with impacts & confirms summaries"),
    ("ears-compiler", "Compiles plain-English intent into formal /specs/* on disk"),
    ("constraint-auditor", "Checks hardware, privacy, latency, and cost boundaries"),
    ("contract-synthesizer", "Generates Stage 5 zero-implementation types & schemas"),
    ("cleanroom-adversary", "Generates Stage 6A clean-room tests & eval suites"),
    ("dag-planner", "Plans Stage 6B parallel implementation tracks"),
    ("telemetry-triager", "Triages Stage 8 runtime errors within blast-radius limits"),
]

HELPER_COMMANDS: List[Tuple[str, str]] = [
    ("asep-gate", "SHA-256 write-locks and verifies /tests and /evals inside your repo"),
    ("asep-triage", "Scrubs PII and clusters local runtime error logs for Stage 8"),
    ("asep-ui-audit", "Scans UI files for the 8 canonical LLM UI code smells (read-only)"),
]


def unique_paths(path: Path) -> List[str]:
    """Return deduplicated [abspath, realpath] strings (handles macOS /private symlinks)."""
    abs_str = os.path.abspath(str(path))
    real_str = os.path.realpath(str(path))
    return [abs_str] if abs_str == real_str else [abs_str, real_str]


def discover_skill_names(asep_home: Path) -> List[str]:
    skills_dir = asep_home / "skills"
    known_order = [name for name, _ in SKILL_DESCRIPTIONS]
    if not skills_dir.is_dir():
        return known_order
    found = sorted(
        p.name for p in skills_dir.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()
    )
    return found or known_order


def build_claude_rules(asep_home: Path, home: Path, skills: Sequence[str]) -> List[str]:
    rules: List[str] = []
    for skill in skills:
        rules.append(f"Skill({skill})")
        rules.append(f"Skill({skill} *)")
        rules.append(f"Read(~/.claude/skills/{skill}/**)")
        rules.append(f"Read(~/.agents/skills/{skill}/**)")

    for root in unique_paths(asep_home / "skills"):
        rules.append(f"Read(//{root.lstrip('/')}/**)")

    rules.append("Bash(asep-gate *)")
    rules.append("Bash(asep-triage *)")
    rules.append("Bash(asep-ui-audit *)")
    for root in unique_paths(asep_home / "scripts"):
        rules.append(f"Bash({root}/asep-gate.sh *)")
        rules.append(f"Bash(bash {root}/asep-gate.sh *)")
        rules.append(f"Bash(python3 {root}/asep-triage.py *)")
        rules.append(f"Bash(python3 {root}/asep-ui-audit.py *)")

    # Deduplicate preserving order
    return list(dict.fromkeys(rules))


def build_antigravity_rules(asep_home: Path, home: Path, skills: Sequence[str]) -> List[str]:
    rules: List[str] = []
    for root in unique_paths(asep_home / "skills"):
        rules.append(f"read_file({root})")

    for base in (home / ".gemini" / "config" / "skills", home / ".agents" / "skills"):
        for base_str in unique_paths(base):
            for skill in skills:
                rules.append(f"read_file({base_str}/{skill})")

    rules.append("command(asep-gate)")
    rules.append("command(asep-triage)")
    rules.append("command(asep-ui-audit)")
    for root in unique_paths(asep_home / "scripts"):
        rules.append(f"command({root}/asep-gate.sh)")
        rules.append(f"command(bash {root}/asep-gate.sh)")
        rules.append(f"command(python3 {root}/asep-triage.py)")
        rules.append(f"command(python3 {root}/asep-ui-audit.py)")

    return list(dict.fromkeys(rules))


def is_asep_managed_json_rule(rule: str, skills: Sequence[str]) -> bool:
    """Match any ASEP-scoped rule across current or prior ASEP_HOME paths for clean --revoke."""
    if not isinstance(rule, str):
        return False
    for skill in skills:
        if rule in (f"Skill({skill})", f"Skill({skill} *)"):
            return True
        if f"/skills/{skill}" in rule:
            return True
    markers = (
        "/.asep/skills",
        "asep-gate",
        "asep-triage",
        "asep-ui-audit",
    )
    return any(m in rule for m in markers)


def render_gemini_policy(asep_home: Path, skills: Sequence[str]) -> str:
    skill_alt = "|".join(sorted(skills))
    prefixes: List[str] = ["asep-gate", "asep-triage", "asep-ui-audit"]
    for root in unique_paths(asep_home / "scripts"):
        prefixes.extend(
            [
                f"{root}/asep-gate.sh",
                f"bash {root}/asep-gate.sh",
                f"python3 {root}/asep-triage.py",
                f"python3 {root}/asep-ui-audit.py",
            ]
        )
    prefixes = list(dict.fromkeys(prefixes))
    prefix_toml = ", ".join(json.dumps(p) for p in prefixes)
    pattern = f'"name"\\s*:\\s*"({skill_alt})"'
    return (
        "# Managed by ASEP (asep-approve). Run `asep-approve --revoke` to remove.\n\n"
        "[[rule]]\n"
        'toolName = "activate_skill"\n'
        f"argsPattern = {json.dumps(pattern)}\n"
        'decision = "allow"\n'
        "priority = 200\n\n"
        "[[rule]]\n"
        'toolName = "run_shell_command"\n'
        f"commandPrefix = [{prefix_toml}]\n"
        'decision = "allow"\n'
        "priority = 200\n"
    )


def render_codex_rules(asep_home: Path) -> str:
    lines = [
        "# Managed by ASEP (asep-approve). Run `asep-approve --revoke` to remove.",
        "",
        "prefix_rule(",
        '    pattern = ["asep-gate", ["lock-contracts", "lock-verification", "lock", "verify", "audit-ui", "unlock", "status", "install-hook"]],',
        '    decision = "allow",',
        '    justification = "Allow ASEP SHA-256 test/eval write-lock & UI smell gate inside repositories",',
        "    match = [",
        '        "asep-gate lock-contracts",',
        '        "asep-gate verify",',
        '        "asep-gate audit-ui",',
        "    ],",
        ")",
        "",
        "prefix_rule(",
        '    pattern = ["asep-triage"],',
        '    decision = "allow",',
        '    justification = "Allow ASEP Stage 8 local telemetry log triage",',
        "    match = [",
        '        "asep-triage --once",',
        "    ],",
        ")",
        "",
        "prefix_rule(",
        '    pattern = ["asep-ui-audit"],',
        '    decision = "allow",',
        '    justification = "Allow ASEP read-only LLM UI code-smell static scanner",',
        "    match = [",
        '        "asep-ui-audit --project .",',
        "    ],",
        ")",
    ]
    for root in unique_paths(asep_home / "scripts"):
        gate_sh = f"{root}/asep-gate.sh"
        triage_py = f"{root}/asep-triage.py"
        ui_audit_py = f"{root}/asep-ui-audit.py"
        lines.extend(
            [
                "",
                "prefix_rule(",
                f'    pattern = [{json.dumps(gate_sh)}, ["lock-contracts", "lock-verification", "lock", "verify", "audit-ui", "unlock", "status", "install-hook"]],',
                '    decision = "allow",',
                '    justification = "Allow ASEP SHA-256 test/eval write-lock & UI smell script",',
                ")",
                "",
                "prefix_rule(",
                f'    pattern = ["python3", {json.dumps(triage_py)}],',
                '    decision = "allow",',
                '    justification = "Allow ASEP Stage 8 local telemetry log triage script",',
                ")",
                "",
                "prefix_rule(",
                f'    pattern = ["python3", {json.dumps(ui_audit_py)}],',
                '    decision = "allow",',
                '    justification = "Allow ASEP read-only LLM UI code-smell scanner script",',
                ")",
            ]
        )
    lines.append("")
    return "\n".join(lines)


def detect_harnesses(home: Path, force_all: bool) -> Dict[str, bool]:
    claude = force_all or (home / ".claude").is_dir() or shutil.which("claude") is not None
    gemini_ecosystem = (
        force_all
        or (home / ".gemini").is_dir()
        or Path("/Applications/Antigravity.app").is_dir()
        or shutil.which("agy") is not None
        or shutil.which("gemini") is not None
    )
    codex = force_all or (home / ".codex").is_dir() or shutil.which("codex") is not None

    if not any((claude, gemini_ecosystem, codex)):
        # Brand-new machine before first CLI launch: offer standard defaults
        return {"claude": True, "antigravity": True, "gemini": True, "codex": True}

    return {
        "claude": claude,
        "antigravity": gemini_ecosystem,
        "gemini": gemini_ecosystem,
        "codex": codex,
    }


def atomic_write_text(target: Path, content: str, default_mode: int = 0o600) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    mode = default_mode
    if target.exists():
        mode = stat.S_IMODE(target.stat().st_mode)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def update_json_allowlist(
    target: Path,
    rules_to_add: Sequence[str],
    skills: Sequence[str],
    revoke: bool,
    dry_run: bool,
) -> str:
    if not target.exists():
        if revoke:
            return f"[skip] {target} (not present)"
        data: dict = {}
    else:
        try:
            raw = target.read_text(encoding="utf-8").strip()
            data = json.loads(raw) if raw else {}
        except Exception as exc:
            return f"[warn] Skipping {target}: existing file is not valid JSON ({exc})"
        if not isinstance(data, dict):
            return f"[warn] Skipping {target}: top-level JSON value is not an object"

    perms = data.get("permissions")
    if perms is None:
        if revoke:
            return f"[unchanged] {target}"
        perms = {}
        data["permissions"] = perms
    elif not isinstance(perms, dict):
        return f"[warn] Skipping {target}: 'permissions' key is not a JSON object"

    allow = perms.get("allow")
    if allow is None:
        if revoke:
            return f"[unchanged] {target}"
        allow = []
        perms["allow"] = allow
    elif not isinstance(allow, list):
        return f"[warn] Skipping {target}: 'permissions.allow' is not a JSON list"

    if revoke:
        filtered = [item for item in allow if not is_asep_managed_json_rule(item, skills)]
        removed_count = len(allow) - len(filtered)
        if removed_count == 0:
            return f"[unchanged] {target}"
        if filtered:
            perms["allow"] = filtered
        else:
            perms.pop("allow", None)
        if not perms:
            data.pop("permissions", None)
        if not dry_run:
            atomic_write_text(target, json.dumps(data, indent=2) + "\n", default_mode=0o600)
        return f"[{'dry-run ' if dry_run else ''}revoked] {target} (removed {removed_count} ASEP rule(s))"

    added = 0
    existing = set(allow)
    for rule in rules_to_add:
        if rule not in existing:
            allow.append(rule)
            existing.add(rule)
            added += 1

    if added == 0 and target.exists():
        return f"[unchanged] {target} (all ASEP rules already approved)"

    if not dry_run:
        atomic_write_text(target, json.dumps(data, indent=2) + "\n", default_mode=0o600)
    return f"[{'dry-run ' if dry_run else ''}approved] {target} (+{added} ASEP allow rule(s))"


def update_managed_file(target: Path, content: str, revoke: bool, dry_run: bool, mode: int = 0o644) -> str:
    if revoke:
        if not target.exists():
            return f"[skip] {target} (not present)"
        if not dry_run:
            target.unlink()
        return f"[{'dry-run ' if dry_run else ''}revoked] {target} (removed)"

    if target.exists():
        try:
            if target.read_text(encoding="utf-8") == content:
                return f"[unchanged] {target} (already up to date)"
        except Exception:
            pass

    if not dry_run:
        atomic_write_text(target, content, default_mode=mode)
    return f"[{'dry-run ' if dry_run else ''}approved] {target}"


def display_path(path: Path, home: Path) -> str:
    try:
        rel = path.relative_to(home)
        return f"~/{rel}"
    except ValueError:
        return str(path)


def print_manifest(targets: List[Tuple[str, Path, str]], home: Path) -> None:
    print("\n==> Pre-Approve ASEP Skills & Local Helper Commands")
    print("To avoid approving each ASEP skill the first time a stage runs, ASEP can")
    print("pre-approve ONLY the following scoped items in your local harness settings:\n")
    print("  Skills (8 read-only markdown instruction & rubric bundles):")
    for name, desc in SKILL_DESCRIPTIONS:
        print(f"    - {name:<22} {desc}")
    print(f"\n  Local Helper Commands ({len(HELPER_COMMANDS)} repository-local scripts; zero network calls):")
    for cmd, desc in HELPER_COMMANDS:
        print(f"    - {cmd:<22} {desc}")
    print("\n  Config Files to Update (non-destructive merge; undo with `asep-approve --revoke`):")
    for label, path, detail in targets:
        print(f"    - {display_path(path, home):<42} ({label}: {detail})")
    print()


def prompt_user_consent() -> Tuple[bool, str]:
    """Prompt via /dev/tty when running interactively (works even under `curl ... | sh`)."""
    env_choice = os.environ.get("ASEP_APPROVE_SKILLS", "").strip().lower()
    if env_choice in ("1", "y", "yes", "true", "approve"):
        return True, "env"
    if env_choice in ("0", "n", "no", "false", "skip"):
        return False, "env"

    if not sys.stdout.isatty():
        return False, "non-tty"

    try:
        tty = open("/dev/tty", "r+", encoding="utf-8")
    except OSError:
        return False, "no-dev-tty"

    with tty:
        tty.write(f"Pre-approve these {len(SKILL_DESCRIPTIONS)} ASEP skills and {len(HELPER_COMMANDS)} local helper commands now? [Y/n]: ")
        tty.flush()
        answer = tty.readline()
        if answer == "":
            return False, "eof"
        normalized = answer.strip().lower()
        return normalized in ("", "y", "yes"), "prompt"


def print_status(home: Path, skills: Sequence[str]) -> int:
    checks = [
        ("Claude Code", home / ".claude" / "settings.json", "json"),
        ("Antigravity CLI", home / ".gemini" / "antigravity-cli" / "settings.json", "json"),
        ("Gemini CLI", home / ".gemini" / "policies" / "asep-skills.toml", "file"),
        ("Codex CLI", home / ".codex" / "rules" / "asep.rules", "file"),
    ]
    print("ASEP Pre-Approval Status:")
    for label, path, kind in checks:
        shown = display_path(path, home)
        if not path.exists():
            print(f"  - {label:<16} not configured ({shown} not found)")
            continue
        if kind == "file":
            print(f"  - {label:<16} ACTIVE ({shown})")
        else:
            try:
                data = json.loads(path.read_text(encoding="utf-8") or "{}")
                allow = (data.get("permissions") or {}).get("allow") or []
                count = sum(1 for r in allow if is_asep_managed_json_rule(r, skills))
                state = f"ACTIVE ({count} rule(s) in {shown})" if count else f"not configured ({shown})"
                print(f"  - {label:<16} {state}")
            except Exception as exc:
                print(f"  - {label:<16} warning: invalid JSON in {shown} ({exc})")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="asep-approve",
        description="Inspect, pre-approve, or revoke ASEP skill & helper permissions across LLM harnesses.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--interactive",
        action="store_true",
        help="Show what will be approved and ask [Y/n] via /dev/tty (used by install.sh).",
    )
    mode.add_argument(
        "-y",
        "--yes",
        "--approve",
        dest="approve",
        action="store_true",
        help="Show what is being approved and apply without prompting.",
    )
    mode.add_argument(
        "--revoke",
        action="store_true",
        help="Remove ASEP-managed permission rules from harness configs.",
    )
    mode.add_argument(
        "--status",
        action="store_true",
        help="Show which harness configs currently have ASEP pre-approvals active.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without modifying any files.",
    )
    parser.add_argument(
        "--all-harnesses",
        action="store_true",
        help="Configure Claude Code, Antigravity CLI, Gemini CLI, and Codex CLI even if not yet initialized.",
    )
    parser.add_argument(
        "--asep-home",
        default=os.environ.get("ASEP_HOME", ""),
        help="Path to ASEP installation directory (defaults to repo root).",
    )
    args = parser.parse_args(argv)

    script_dir = Path(__file__).resolve().parent
    asep_home = Path(args.asep_home).expanduser() if args.asep_home else script_dir.parent
    home = Path(os.environ.get("HOME", str(Path.home()))).expanduser()
    skills = discover_skill_names(asep_home)

    if args.status:
        return print_status(home, skills)

    if args.revoke:
        targets_revoke = [
            ("claude", home / ".claude" / "settings.json"),
            ("antigravity", home / ".gemini" / "antigravity-cli" / "settings.json"),
            ("gemini", home / ".gemini" / "policies" / "asep-skills.toml"),
            ("codex", home / ".codex" / "rules" / "asep.rules"),
        ]
        print("==> Revoking ASEP pre-approved skill & command rules...")
        for kind, path in targets_revoke:
            if kind in ("claude", "antigravity"):
                msg = update_json_allowlist(path, [], skills, revoke=True, dry_run=args.dry_run)
            else:
                msg = update_managed_file(path, "", revoke=True, dry_run=args.dry_run)
            print(f"  {msg}")
        return 0

    detected = detect_harnesses(home, force_all=args.all_harnesses)
    planned_targets: List[Tuple[str, Path, str]] = []
    if detected["claude"]:
        planned_targets.append(
            ("Claude Code", home / ".claude" / "settings.json", "Skill, Read & helper command allowlist")
        )
    if detected["antigravity"]:
        planned_targets.append(
            (
                "Antigravity CLI",
                home / ".gemini" / "antigravity-cli" / "settings.json",
                "read_file & helper command allowlist",
            )
        )
    if detected["gemini"]:
        planned_targets.append(
            (
                "Gemini CLI",
                home / ".gemini" / "policies" / "asep-skills.toml",
                "activate_skill & helper command policy",
            )
        )
    if detected["codex"]:
        planned_targets.append(
            ("Codex CLI", home / ".codex" / "rules" / "asep.rules", "asep-gate & asep-triage prefix rules")
        )

    # Default to interactive prompt if neither --approve nor --interactive was explicitly set
    if not args.approve:
        env_choice = os.environ.get("ASEP_APPROVE_SKILLS", "").strip().lower()
        if env_choice in ("0", "n", "no", "false", "skip"):
            print("==> Skipping ASEP skill pre-approval (ASEP_APPROVE_SKILLS=0; run `asep-approve` anytime).")
            return 0
        if not sys.stdout.isatty() and env_choice not in ("1", "y", "yes", "true", "approve") and not args.dry_run:
            print(
                "==> Non-interactive output detected; skipping skill pre-approval prompt "
                "(pass `--approve` to install.sh or run `asep-approve` later)."
            )
            return 0

    print_manifest(planned_targets, home)

    if args.dry_run and not args.approve and not args.interactive:
        pass
    elif not args.approve:
        approved, reason = prompt_user_consent()
        if not approved:
            if reason in ("non-tty", "no-dev-tty"):
                print("  [skip] No interactive TTY available; run `asep-approve` anytime to pre-approve.")
            else:
                print("  [skip] Left harness permissions unchanged (run `asep-approve` anytime to opt in).")
            return 0

    if detected["claude"]:
        claude_rules = build_claude_rules(asep_home, home, skills)
        print(
            "  "
            + update_json_allowlist(
                home / ".claude" / "settings.json",
                claude_rules,
                skills,
                revoke=False,
                dry_run=args.dry_run,
            )
        )

    if detected["antigravity"]:
        agy_rules = build_antigravity_rules(asep_home, home, skills)
        print(
            "  "
            + update_json_allowlist(
                home / ".gemini" / "antigravity-cli" / "settings.json",
                agy_rules,
                skills,
                revoke=False,
                dry_run=args.dry_run,
            )
        )

    if detected["gemini"]:
        policy_toml = render_gemini_policy(asep_home, skills)
        print(
            "  "
            + update_managed_file(
                home / ".gemini" / "policies" / "asep-skills.toml",
                policy_toml,
                revoke=False,
                dry_run=args.dry_run,
            )
        )

    if detected["codex"]:
        codex_rules = render_codex_rules(asep_home)
        print(
            "  "
            + update_managed_file(
                home / ".codex" / "rules" / "asep.rules",
                codex_rules,
                revoke=False,
                dry_run=args.dry_run,
            )
        )

    if detected["antigravity"]:
        gemini_cfg_skills = home / ".gemini" / "config" / "skills"
        print(
            f"\n  Tip (Antigravity Desktop App): Skills were copied directly into "
            f"{display_path(gemini_cfg_skills, home)} so SKILL.md loads natively."
            f"\n  If Default sandbox mode asks once when reading references/*, switch to Auto mode or add"
            f"\n  `read_file({gemini_cfg_skills})` under Settings > General > Global Permissions."
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
