#!/usr/bin/env bash
set -euo pipefail

# ASEP Clean-Room Defense-in-Depth Gate
# Combines OS read-only permissions (chmod a-w), cryptographic SHA-256 lock manifests
# (.asep/lock.json), and a git pre-commit guard so Stage 7/8 agents cannot silently
# modify /contracts/*, /tests/*, or /evals/* (outside /evals/candidates/).
#
# Usage:
#   ./scripts/asep-gate.sh lock-contracts    [--project <dir>]
#   ./scripts/asep-gate.sh lock-verification [--project <dir>]
#   ./scripts/asep-gate.sh verify            [--project <dir>] [--skip-ui-audit] [--strict-ui]
#   ./scripts/asep-gate.sh audit-ui          [--project <dir>] [--strict] [--json]
#   ./scripts/asep-gate.sh unlock --reason "<ticket-or-pr-id>" [--project <dir>]
#   ./scripts/asep-gate.sh status            [--project <dir>]

SCRIPT_PATH="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "${BASH_SOURCE[0]}")"
SCRIPT_DIR="$(dirname "$SCRIPT_PATH")"
UI_AUDIT_SCRIPT="${SCRIPT_DIR}/asep-ui-audit.py"

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <lock-contracts|lock-verification|verify|audit-ui|unlock|status> [--project <dir>] [--reason <text>]" >&2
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
    --strict-ui)
      STRICT_UI=true
      shift
      ;;
    -h|--help)
      echo "Usage: $0 <lock-contracts|lock-verification|verify|audit-ui|unlock|status> [--project <dir>] [--reason <text>] [--skip-ui-audit] [--strict-ui]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

PROJECT_DIR="$(cd "${PROJECT_DIR}" && pwd)"

python3 - "${ACTION}" "${PROJECT_DIR}" "${REASON}" "${SCRIPT_PATH}" "${UI_AUDIT_SCRIPT}" "${SKIP_UI_AUDIT}" "${STRICT_UI}" <<'PYEOF'
import hashlib
import json
import os
import stat
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

action, project_raw, reason, script_path, ui_audit_script, skip_ui_raw, strict_ui_raw = sys.argv[1:8]
skip_ui_audit = skip_ui_raw.lower() == "true"
strict_ui = strict_ui_raw.lower() == "true"
project = Path(project_raw).resolve()
asep_dir = project / ".asep"
lock_file = asep_dir / "lock.json"
audit_log = asep_dir / "audit.log"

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


def collect_scope_files(scope: str) -> dict[str, str]:
    scope_dir = project / scope
    entries: dict[str, str] = {}
    if not scope_dir.exists():
        return entries
    for root, dirs, files in os.walk(scope_dir):
        root_path = Path(root)
        rel_root = root_path.relative_to(project).as_posix()
        if is_excluded(rel_root):
            dirs[:] = []
            continue
        dirs[:] = sorted(
            d for d in dirs
            if not is_excluded((root_path / d).relative_to(project).as_posix())
        )
        for fname in sorted(files):
            fpath = root_path / fname
            rel_posix = fpath.relative_to(project).as_posix()
            if is_excluded(rel_posix) or fpath.is_symlink():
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


def install_pre_commit_hook() -> None:
    git_hooks = project / ".git" / "hooks"
    if not git_hooks.is_dir():
        return
    hook_file = git_hooks / "pre-commit"
    marker_start = "# >>> ASEP CLEAN-ROOM LOCK >>>"
    marker_end = "# <<< ASEP CLEAN-ROOM LOCK <<<"
    hook_block = (
        f"{marker_start}\n"
        f'if [ -f ".asep/lock.json" ]; then\n'
        f'  "{script_path}" verify --project "." || exit 1\n'
        f"fi\n"
        f"{marker_end}\n"
    )
    if hook_file.exists():
        existing = hook_file.read_text(encoding="utf-8")
        if marker_start in existing:
            return
        content = existing.rstrip() + "\n\n" + hook_block
    else:
        content = "#!/usr/bin/env bash\nset -e\n\n" + hook_block
    hook_file.write_text(content, encoding="utf-8")
    hook_file.chmod(hook_file.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def load_manifest() -> dict:
    if lock_file.exists():
        return json.loads(lock_file.read_text(encoding="utf-8"))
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
    for s in scopes_to_add:
        if (project / s).exists():
            set_writable(s)
            if s == "evals":
                (project / "evals" / "candidates").mkdir(parents=True, exist_ok=True)
            scoped_files = collect_scope_files(s)
            # Remove stale entries for this scope before updating
            manifest["files"] = {
                k: v for k, v in manifest["files"].items()
                if not (k == s or k.startswith(f"{s}/"))
            }
            manifest["files"].update(scoped_files)
            if s not in manifest["locked_scopes"]:
                manifest["locked_scopes"].append(s)
            set_readonly(s)

    manifest["active"] = True
    save_manifest(manifest)
    install_pre_commit_hook()
    append_audit(action.upper(), f"scopes={manifest['locked_scopes']} files={len(manifest['files'])}")
    print(f"[LOCKED] Scopes {manifest['locked_scopes']} ({len(manifest['files'])} file(s)) write-locked and hashed in .asep/lock.json.")

elif action == "verify":
    manifest = load_manifest()
    if not manifest.get("active"):
        print("[WARN] .asep/lock.json is missing or unlocked; clean-room lock is NOT active.", file=sys.stderr)
        sys.exit(1)

    expected_files: dict[str, str] = manifest.get("files", {})
    actual_files: dict[str, str] = {}
    for s in manifest.get("locked_scopes", []):
        actual_files.update(collect_scope_files(s))

    errors: list[str] = []
    for rel_path, exp_hash in sorted(expected_files.items()):
        if rel_path not in actual_files:
            errors.append(f"DELETED:  {rel_path}")
        elif actual_files[rel_path] != exp_hash:
            errors.append(f"MODIFIED: {rel_path}")

    for rel_path in sorted(actual_files.keys()):
        if rel_path not in expected_files:
            errors.append(f"INJECTED: {rel_path}")

    if errors:
        print("[TAMPER_DETECTED] Clean-room verification FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        sys.exit(1)

    print(f"[PASS] Clean-room integrity verified ({len(expected_files)} locked file(s) match SHA-256 manifest).")

    if not skip_ui_audit:
        if not Path(ui_audit_script).is_file():
            sys.exit("Required UI scanner missing")
        cmd = [sys.executable, ui_audit_script, "--project", str(project)]
        if strict_ui:
            cmd.append("--strict")
        ui_res = subprocess.run(cmd, text=True, capture_output=True)
        if ui_res.stdout.strip():
            print(ui_res.stdout.strip())
        if ui_res.stderr.strip():
            print(ui_res.stderr.strip(), file=sys.stderr)
        if ui_res.returncode != 0:
            sys.exit(ui_res.returncode)

elif action == "unlock":
    if not reason.strip():
        print("[FAIL] 'unlock' requires --reason \"<ticket-or-pr-id>\" for the audit trail.", file=sys.stderr)
        sys.exit(1)
    manifest = load_manifest()
    for s in manifest.get("locked_scopes", []):
        set_writable(s)
    manifest["active"] = False
    save_manifest(manifest)
    append_audit("UNLOCK", f"reason={reason}")
    print(f"[UNLOCKED] Restored write permissions for scopes {manifest.get('locked_scopes', [])} (reason: {reason}).")

elif action == "status":
    manifest = load_manifest()
    state = "ACTIVE" if manifest.get("active") else "UNLOCKED"
    print(f"Lock state: {state}")
    print(f"Scopes:     {manifest.get('locked_scopes', [])}")
    print(f"Files:      {len(manifest.get('files', {}))}")
    print(f"Updated at: {manifest.get('updated_at')}")

else:
    print(f"Unknown action: {action}", file=sys.stderr)
    sys.exit(1)
PYEOF
