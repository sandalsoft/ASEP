#!/usr/bin/env bash
set -euo pipefail

# ASEP Clean-Room Defense-in-Depth Gate
# Managed projects use read-only scopes and a Git guard where available.
# Existing projects retain their hooks and permissions and use direct verification.
#
# Usage:
#   ./scripts/asep-gate.sh lock-contracts    [--project <dir>] [--preserve]
#   ./scripts/asep-gate.sh lock-verification [--project <dir>] [--preserve]
#   ./scripts/asep-gate.sh verify            [--project <dir>] [--skip-ui-audit] [--strict-ui]
#   ./scripts/asep-gate.sh audit-ui          [--project <dir>] [--strict] [--json]
#   ./scripts/asep-gate.sh unlock --reason "<ticket-or-pr-id>" [--project <dir>]
#   ./scripts/asep-gate.sh status            [--project <dir>]

SCRIPT_PATH="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "${BASH_SOURCE[0]}")"
SCRIPT_DIR="$(dirname "$SCRIPT_PATH")"
UI_AUDIT_SCRIPT="${SCRIPT_DIR}/asep-ui-audit.py"

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <lock-contracts|lock-verification|verify|audit-ui|unlock|status> [--project <dir>] [--reason <text>] [--preserve]" >&2
  exit 1
fi

ACTION="$1"
shift

if [[ "${ACTION}" == "audit-ui" ]]; then
  exec python3 "${UI_AUDIT_SCRIPT}" "$@"
fi

PROJECT_DIR="."
REASON=""
SKIP_UI_AUDIT=false
STRICT_UI=false
PRESERVE=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project)
      PROJECT_DIR="${2:-}"
      shift 2
      ;;
    --reason)
      REASON="${2:-}"
      shift 2
      ;;
    --skip-ui-audit)
      SKIP_UI_AUDIT=true
      shift
      ;;
    --preserve)
      PRESERVE=true
      shift
      ;;
    --strict-ui)
      STRICT_UI=true
      shift
      ;;
    -h|--help)
      echo "Usage: $0 <lock-contracts|lock-verification|verify|audit-ui|unlock|status> [--project <dir>] [--reason <text>] [--preserve] [--skip-ui-audit] [--strict-ui]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

PROJECT_DIR="$(cd "${PROJECT_DIR}" && pwd)"

python3 - "${ACTION}" "${PROJECT_DIR}" "${REASON}" "${SCRIPT_PATH}" "${UI_AUDIT_SCRIPT}" "${SKIP_UI_AUDIT}" "${STRICT_UI}" "${PRESERVE}" <<'PYEOF'
import hashlib
import json
import os
import runpy
import shlex
import stat
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

action, project_raw, reason, script_path, ui_audit_script, skip_ui_raw, strict_ui_raw, preserve_raw = sys.argv[1:9]
preserve_requested = preserve_raw == "true"
if preserve_requested and action not in ("lock-contracts", "lock-verification"):
    sys.exit("--preserve applies only when locking a project.")
skip_ui_audit = skip_ui_raw.lower() == "true"
strict_ui = strict_ui_raw.lower() == "true"
project = Path(project_raw).resolve()
asep_dir = project / ".asep"
lock_file = asep_dir / "lock.json"
audit_log = asep_dir / "audit.log"

for path in (asep_dir, lock_file, audit_log):
    if path.is_symlink() or (path != asep_dir and path.exists() and
                            (not path.is_file() or path.stat().st_nlink != 1)):
        sys.exit(f"Unsafe ASEP record path {path}")

EXCLUDED_REL_PREFIXES = ("evals/candidates/",)


def is_excluded(rel_posix: str) -> bool:
    return rel_posix == "evals/candidates" or any(
        rel_posix.startswith(prefix) for prefix in EXCLUDED_REL_PREFIXES
    )


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_error(error):
    raise error


def collect_scope_files(scope: str, modes=None) -> dict[str, str]:
    scope_dir = project / scope
    entries: dict[str, str] = {}
    if scope not in ("contracts", "tests", "evals") or scope_dir.is_symlink():
        sys.exit(f"Invalid protected directory {scope}")
    if not scope_dir.exists():
        return entries
    if not scope_dir.is_dir():
        sys.exit(f"Expected directory {scope}")
    for root, dirs, files in os.walk(scope_dir, onerror=scan_error):
        root_path = Path(root)
        rel_root = root_path.relative_to(project).as_posix()
        if is_excluded(rel_root):
            dirs[:] = []
            continue
        dirs[:] = sorted(
            d for d in dirs
            if not is_excluded((root_path / d).relative_to(project).as_posix())
        )
        if modes is not None:
            modes[rel_root] = stat.S_IMODE(root_path.stat().st_mode)
            for name in dirs:
                if (root_path / name).is_symlink():
                    sys.exit(f"Unsupported protected symlink {root_path / name}")
        for fname in sorted(files):
            fpath = root_path / fname
            rel_posix = fpath.relative_to(project).as_posix()
            if is_excluded(rel_posix):
                continue
            if modes is not None:
                if fpath.is_symlink() or not fpath.is_file():
                    sys.exit(f"Unsupported protected file {rel_posix}")
                modes[rel_posix] = stat.S_IMODE(fpath.stat().st_mode)
            if fpath.is_symlink():
                continue
            entries[rel_posix] = sha256_file(fpath)
    return entries


def set_readonly(scope: str) -> None:
    scope_dir = project / scope
    if not scope_dir.exists():
        return
    # Walk bottom-up so files are locked before their parent directories
    for root, dirs, files in os.walk(scope_dir, topdown=False):
        root_path = Path(root)
        rel_root = root_path.relative_to(project).as_posix()
        if is_excluded(rel_root):
            continue
        for fname in files:
            fpath = root_path / fname
            rel_posix = fpath.relative_to(project).as_posix()
            if is_excluded(rel_posix) or fpath.is_symlink():
                continue
            mode = fpath.stat().st_mode
            fpath.chmod(mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
        # Keep 'evals' top dir writable only if needed for evals/candidates creation;
        # ensure evals/candidates exists first before locking 'evals'.
        if rel_root == "evals":
            (project / "evals" / "candidates").mkdir(parents=True, exist_ok=True)
        mode = root_path.stat().st_mode
        root_path.chmod(mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def set_writable(scope: str) -> None:
    scope_dir = project / scope
    if scope not in ("contracts", "tests", "evals") or scope_dir.is_symlink():
        sys.exit(f"Invalid protected directory {scope}")
    if not scope_dir.exists():
        return
    for root, dirs, files in os.walk(scope_dir, topdown=True):
        root_path = Path(root)
        mode = root_path.stat().st_mode
        root_path.chmod(mode | stat.S_IWUSR)
        for fname in files:
            fpath = root_path / fname
            if not fpath.is_symlink():
                fmode = fpath.stat().st_mode
                fpath.chmod(fmode | stat.S_IWUSR)


hook = project / ".git/hooks/pre-commit"
guard = ("#!/bin/sh\n# ASEP clean-room guard\n"
         'if [ -f ".asep/lock.json" ]; then\n'
         f'  exec {shlex.quote(script_path)} verify --project .\nfi\n').encode()


def git(*args):
    return subprocess.run(["git", *args], cwd=project, capture_output=True, text=True)


def hook_state():
    # Never write shared hooks, inherited settings, a custom path or an owner file.
    dotgit = project / ".git"
    if dotgit.is_symlink() or dotgit.is_file():
        return "shared or linked Git directory"
    if not dotgit.is_dir():
        return "no local Git directory"
    if git("config", "--get", "core.hooksPath").returncode != 1:
        return "custom or unavailable Git hooks path"
    if hook.parent.is_symlink() or not hook.parent.is_dir():
        return "unavailable local hooks directory"
    if hook.is_symlink():
        return "owner hook"
    if hook.exists():
        if (hook.is_file() and hook.stat().st_size == len(guard)
                and hook.read_bytes() == guard and os.access(hook, os.X_OK)):
            return "installed"
        return "owner or unrecognized hook"
    return "absent"


def existing_project():
    # Package metadata is useful even before the first commit. An unversioned
    # source tree can be ambiguous, so the orchestrator explicitly uses --preserve.
    if any((project / name).exists() for name in
           ("package.json", "pyproject.toml", "Cargo.toml", "go.mod", "Package.swift",
            "pom.xml", "build.gradle", "Gemfile", "composer.json")):
        return True
    if (project / ".git").exists() or (project / ".git").is_symlink():
        return hook_state() != "absent" or git("rev-parse", "--verify", "HEAD").returncode == 0
    # A nested app may belong to a larger checkout.
    return (any((parent / ".git").exists() for parent in project.parents)
            or any((project / name).exists() for name in ("src", "app", "Sources")))


def report_guard(preserve):
    state = hook_state()
    if state == "installed":
        print("[HOOK] ASEP guard installed.")
    else:
        print(f"[INCOMPLETE] Automatic Git enforcement unconfirmed ({state}). "
              "Run asep-gate verify directly and require it in CI.", file=sys.stderr)
    if preserve:
        print("[PRESERVE] Project permissions and hooks remain owner-managed.")


def ui_scan(**options):
    if not Path(ui_audit_script).is_file():
        sys.exit("Required UI scanner missing")
    scanner = runpy.run_path(ui_audit_script)
    code, report = scanner["audit_project"](project, **options)
    if options.get("snapshot"):
        return report["baseline"]
    print(scanner["format_human_report"](report), file=sys.stderr if code else sys.stdout)
    if code:
        sys.exit(code)


def load_manifest() -> dict:
    if lock_file.exists():
        manifest = json.loads(lock_file.read_text(encoding="utf-8"))
        if manifest.get("mode", "managed") not in ("managed", "preserve"):
            sys.exit("Unrecognized lock mode")
        if any(s not in ("contracts", "tests", "evals") for s in manifest["locked_scopes"]):
            sys.exit("Invalid lock scope")
        return manifest
    return {"active": False, "locked_scopes": [], "files": {}, "updated_at": None}


def save_manifest(manifest: dict) -> None:
    asep_dir.mkdir(parents=True, exist_ok=True)
    manifest["updated_at"] = datetime.now(timezone.utc).isoformat()
    lock_file.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def append_audit(event: str, detail: str) -> None:
    asep_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).isoformat()
    with audit_log.open("a", encoding="utf-8") as f:
        f.write(f"{ts}\t{event}\t{detail}\n")


if (asep_dir / "maintenance-pending").exists() and action != "status":
    if action != "verify" or os.getenv("ASEP_VERIFY_TRANSACTION") != "1":
        sys.exit("Pending test maintenance. Inspect maintenance.log and restore or finish before continuing.")

if action in ("lock-contracts", "lock-verification"):
    scopes_to_add = ["contracts"] if action == "lock-contracts" else ["tests", "evals"]
    missing_dirs = [s for s in scopes_to_add if not (project / s).exists()]
    if action == "lock-contracts" and "contracts" in missing_dirs:
        print("[FAIL] Cannot lock contracts: 'contracts/' directory does not exist.", file=sys.stderr)
        sys.exit(1)
    if action == "lock-verification" and not (project / "tests").exists():
        print("[FAIL] Cannot lock verification: 'tests/' directory does not exist.", file=sys.stderr)
        sys.exit(1)

    manifest = load_manifest()
    if not lock_file.exists():
        if audit_log.exists():
            sys.exit("Missing prior lock. Review the existing audit log before continuing.")
        manifest["mode"] = "preserve" if preserve_requested or existing_project() else "managed"
    preserve = manifest.get("mode") == "preserve"
    if preserve_requested and not preserve:
        sys.exit("Existing managed lock cannot be downgraded to preservation mode.")
    if preserve:
        if manifest["active"]:
            # Adding a scope must never refresh a prior test hash or UI exception.
            for scope in manifest["locked_scopes"]:
                modes = {}
                files = collect_scope_files(scope, modes)
                expected = {k: v for k, v in manifest["files"].items() if k.startswith(scope + "/")}
                expected_modes = {k: v for k, v in manifest["modes"].items()
                                  if k == scope or k.startswith(scope + "/")}
                if files != expected or modes != expected_modes:
                    sys.exit(f"Protected scope changed before re-locking {scope}. Run verify.")
        else:
            required = set(manifest["locked_scopes"]) | set(manifest.get("pending_scopes", []))
            manifest.update(files={}, modes={}, locked_scopes=[], ui=ui_scan(snapshot=True),
                            pending_scopes=sorted(required))
    for scope in scopes_to_add:
        directory = project / scope
        if directory.is_symlink():
            sys.exit(f"Invalid protected directory {scope}")
        if not directory.exists():
            continue
        if preserve and scope in manifest["locked_scopes"]:
            continue
        if not preserve:
            set_writable(scope)
            if scope == "evals":
                (directory / "candidates").mkdir(exist_ok=True)
        scoped_files = collect_scope_files(scope, manifest["modes"] if preserve else None)
        manifest["files"] = {k: v for k, v in manifest["files"].items()
                             if not k.startswith(scope + "/")}
        manifest["files"].update(scoped_files)
        if scope not in manifest["locked_scopes"]:
            manifest["locked_scopes"].append(scope)
        if not preserve:
            set_readonly(scope)

    manifest["active"] = True
    if preserve:
        manifest["pending_scopes"] = sorted(set(manifest["pending_scopes"]) - set(manifest["locked_scopes"]))
    save_manifest(manifest)
    if not preserve and hook_state() == "absent":
        with hook.open("xb") as stream:
            stream.write(guard)
            os.fchmod(stream.fileno(), 0o755)
    report_guard(preserve)
    mode = "preserve" if preserve else "managed"
    append_audit(action.upper(), f"mode={mode} scopes={manifest['locked_scopes']} files={len(manifest['files'])}")
    print(f"[LOCKED] {mode} · {manifest['locked_scopes']} ({len(manifest['files'])} hashes in .asep/lock.json).")

elif action == "verify":
    manifest = load_manifest()
    if not manifest.get("active"):
        print("[WARN] .asep/lock.json is missing or unlocked; clean-room lock is NOT active.", file=sys.stderr)
        sys.exit(1)

    expected_files: dict[str, str] = manifest.get("files", {})
    actual_files: dict[str, str] = {}
    preserve = manifest.get("mode") == "preserve"
    actual_modes = {} if preserve else None
    for s in manifest.get("locked_scopes", []):
        actual_files.update(collect_scope_files(s, actual_modes))

    errors: list[str] = []
    if manifest.get("pending_scopes"):
        errors.append(f"INCOMPLETE: re-lock {manifest['pending_scopes']} before verification")
    for rel_path, exp_hash in sorted(expected_files.items()):
        if rel_path not in actual_files:
            errors.append(f"DELETED:  {rel_path}")
        elif actual_files[rel_path] != exp_hash:
            errors.append(f"MODIFIED: {rel_path}")

    for rel_path in sorted(actual_files.keys()):
        if rel_path not in expected_files:
            errors.append(f"INJECTED: {rel_path}")

    if preserve:
        for path, mode in manifest["modes"].items():
            if path not in actual_modes and path not in expected_files:
                errors.append(f"DELETED:  {path}/")
            elif path in actual_modes and actual_modes[path] != mode:
                errors.append(f"MODE CHANGED: {path}")
    if errors:
        print("[TAMPER_DETECTED] Clean-room verification FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
    else:
        print(f"[PASS] Clean-room integrity verified ({len(expected_files)} locked file(s) match SHA-256 manifest).")
        report_guard(preserve)
        print("[SEPARATE] Run the project's native tests independently. This check covers integrity and UI only.")
    if not skip_ui_audit:
        ui_scan(strict_warnings=strict_ui, baseline=manifest["ui"] if preserve else None)
    else:
        print("[INCOMPLETE] UI audit skipped.", file=sys.stderr)
    if errors:
        sys.exit(1)

elif action == "unlock":
    if not reason.strip():
        print("[FAIL] 'unlock' requires --reason \"<ticket-or-pr-id>\" for the audit trail.", file=sys.stderr)
        sys.exit(1)
    if not lock_file.exists():
        sys.exit("No lock to release.")
    manifest = load_manifest()
    if manifest.get("mode") != "preserve":
        for s in manifest.get("locked_scopes", []):
            set_writable(s)
    manifest["active"] = False
    save_manifest(manifest)
    append_audit("UNLOCK", f"reason={reason}")
    print(f"[UNLOCKED] Released scopes {manifest.get('locked_scopes', [])} (reason: {reason}).")

elif action == "status":
    manifest = load_manifest()
    state = "ACTIVE" if manifest.get("active") else "UNLOCKED"
    print(f"Lock state: {state}")
    print(f"Mode:       {manifest.get('mode', 'managed') if lock_file.exists() else 'unconfigured'}")
    if not lock_file.exists():
        print(f"Default on first lock: {'preserve' if existing_project() else 'managed'}")
        print("For an existing app use --preserve on the first lock.")
    if manifest.get("pending_scopes"):
        print(f"Pending:    {manifest['pending_scopes']}")
    report_guard(manifest.get("mode") == "preserve")
    print(f"Scopes:     {manifest.get('locked_scopes', [])}")
    print(f"Files:      {len(manifest.get('files', {}))}")
    print(f"Updated at: {manifest.get('updated_at')}")

else:
    print(f"Unknown action: {action}", file=sys.stderr)
    sys.exit(1)
PYEOF
