#!/usr/bin/env bash
set -euo pipefail

# Links or copies all ASEP skills from this repository into vendor-specific skill directories.
# Usage:
#   ./scripts/link-skills.sh [--copy] [--dry-run] [--unlink] [--target <dir>]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SKILLS_SRC="${REPO_ROOT}/skills"

COPY_MODE=false
DRY_RUN=false
UNLINK=false
CUSTOM_TARGETS=()

DEFAULT_TARGETS=(
  "${HOME}/.claude/skills"
  "${HOME}/.codex/skills"
  "${HOME}/.gemini/config/skills"
  "${HOME}/.gemini/skills"
  "${HOME}/.cursor/skills"
  "${HOME}/.agents/skills"
)

vendor_present() {
  local target_dir="$1"
  case "${target_dir}" in
    "${HOME}/.agents/skills")
      return 0
      ;;
    "${HOME}/.claude/skills")
      [[ -d "${HOME}/.claude" ]] || command -v claude >/dev/null 2>&1
      ;;
    "${HOME}/.codex/skills")
      [[ -d "${HOME}/.codex" ]] || command -v codex >/dev/null 2>&1
      ;;
    "${HOME}/.gemini/config/skills"|"${HOME}/.gemini/skills")
      [[ -d "${HOME}/.gemini" || -d "/Applications/Antigravity.app" ]] || command -v agy >/dev/null 2>&1 || command -v gemini >/dev/null 2>&1
      ;;
    "${HOME}/.cursor/skills")
      [[ -d "${HOME}/.cursor" || -d "/Applications/Cursor.app" ]] || command -v cursor >/dev/null 2>&1
      ;;
    *)
      [[ -d "$(dirname "${target_dir}")" ]]
      ;;
  esac
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --copy) COPY_MODE=true; shift ;;
    --dry-run) DRY_RUN=true; shift ;;
    --unlink) UNLINK=true; shift ;;
    --target)
      if [[ -z "${2:-}" ]]; then
        echo "Error: --target requires a directory path" >&2
        exit 1
      fi
      CUSTOM_TARGETS+=("$2")
      shift 2
      ;;
    -h|--help)
      echo "Usage: $0 [--copy] [--dry-run] [--unlink] [--target <dir>]"
      echo "Links (or copies with --copy) skills from ${SKILLS_SRC} into vendor skill directories."
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

REPO_COMMIT="unknown"
REPO_BRANCH="unknown"
if git -C "${REPO_ROOT}" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  REPO_COMMIT="$(git -C "${REPO_ROOT}" rev-parse --short HEAD 2>/dev/null || echo "unknown")"
  REPO_BRANCH="$(git -C "${REPO_ROOT}" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown")"
fi

stamp_skill_metadata() {
  local skill_md="$1"
  local repo_commit="$2"
  local skill_commit="$3"
  if ! command -v python3 >/dev/null 2>&1; then
    return 0
  fi
  python3 - "$skill_md" "$repo_commit" "$skill_commit" <<'PY'
import re
import sys
from pathlib import Path

skill_md = Path(sys.argv[1])
repo_commit = sys.argv[2]
skill_commit = sys.argv[3]

text = skill_md.read_text(encoding="utf-8")
m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.DOTALL)
if not m:
    sys.exit(0)

fm_lines = m.group(1).splitlines()
body = m.group(2)

# Find metadata: block and replace/insert commit & skill_commit
out = []
in_meta = False
stamped = False
meta_indent = "  "

for i, line in enumerate(fm_lines):
    if re.match(r"^metadata:\s*$", line):
        in_meta = True
        out.append(line)
        continue
    if in_meta:
        if line and not line[0].isspace():
            if not stamped:
                out.append(f'{meta_indent}commit: "{repo_commit}"')
                out.append(f'{meta_indent}skill_commit: "{skill_commit}"')
                stamped = True
            in_meta = False
            out.append(line)
            continue
        if re.match(r"^\s+(commit|skill_commit):\s*", line):
            continue
        indent_m = re.match(r"^(\s+)", line)
        if indent_m:
            meta_indent = indent_m.group(1)
        out.append(line)
        continue
    out.append(line)

if in_meta and not stamped:
    out.append(f'{meta_indent}commit: "{repo_commit}"')
    out.append(f'{meta_indent}skill_commit: "{skill_commit}"')
    stamped = True
elif not stamped:
    out.append("metadata:")
    out.append(f'  commit: "{repo_commit}"')
    out.append(f'  skill_commit: "{skill_commit}"')

skill_md.write_text("---\n" + "\n".join(out) + "\n---\n" + body, encoding="utf-8")
PY
}

if [[ ${#CUSTOM_TARGETS[@]} -gt 0 ]]; then
  TARGETS=("${CUSTOM_TARGETS[@]}")
else
  TARGETS=("${DEFAULT_TARGETS[@]}")
fi

for target_dir in "${TARGETS[@]}"; do
  if [[ ${#CUSTOM_TARGETS[@]} -eq 0 ]] && ! vendor_present "${target_dir}"; then
    echo "[skip] ${target_dir} (harness not detected; pass --target to force)"
    continue
  fi

  if [[ "${UNLINK}" == false ]]; then
    if [[ "${DRY_RUN}" == true ]]; then
      echo "[dry-run] mkdir -p ${target_dir}"
    else
      mkdir -p "${target_dir}"
    fi
  fi

  for skill_path in "${SKILLS_SRC}"/*; do
    [[ -d "${skill_path}" && -f "${skill_path}/SKILL.md" ]] || continue
    skill_name="$(basename "${skill_path}")"
    link_path="${target_dir}/${skill_name}"

    if [[ "${UNLINK}" == true ]]; then
      if [[ -L "${link_path}" ]]; then
        if [[ "${DRY_RUN}" == true ]]; then
          echo "[dry-run] rm ${link_path}"
        else
          rm "${link_path}"
          echo "[unlinked] ${link_path}"
        fi
      elif [[ -d "${link_path}" && -f "${link_path}/.asep-managed" ]]; then
        if [[ "${DRY_RUN}" == true ]]; then
          echo "[dry-run] rm -rf ${link_path}"
        else
          rm -rf "${link_path}"
          echo "[removed] ${link_path}"
        fi
      fi
    else
      if [[ -e "${link_path}" && ! -L "${link_path}" && ! -f "${link_path}/.asep-managed" ]]; then
        echo "[warn] ${link_path} exists and is not managed by ASEP; skipping."
        continue
      fi

      if [[ "${COPY_MODE}" == true ]]; then
        SKILL_COMMIT="${REPO_COMMIT}"
        if [[ "${REPO_COMMIT}" != "unknown" ]]; then
          SKILL_COMMIT="$(git -C "${REPO_ROOT}" log -1 --format=%h -- "skills/${skill_name}" 2>/dev/null || echo "${REPO_COMMIT}")"
          [[ -n "${SKILL_COMMIT}" ]] || SKILL_COMMIT="${REPO_COMMIT}"
        fi

        if [[ "${DRY_RUN}" == true ]]; then
          echo "[dry-run] cp -R ${skill_path} ${link_path} (commit: ${REPO_COMMIT}, skill_commit: ${SKILL_COMMIT})"
        else
          rm -rf "${link_path}"
          cp -R "${skill_path}" "${link_path}"
          cat > "${link_path}/.asep-managed" <<EOF
Managed by ASEP (${REPO_ROOT})
branch: ${REPO_BRANCH}
commit: ${REPO_COMMIT}
skill_commit: ${SKILL_COMMIT}
EOF
          stamp_skill_metadata "${link_path}/SKILL.md" "${REPO_COMMIT}" "${SKILL_COMMIT}"
          echo "[copied] ${link_path} <- ${skill_path} (commit: ${REPO_COMMIT}, skill_commit: ${SKILL_COMMIT})"
        fi
      else
        if [[ "${DRY_RUN}" == true ]]; then
          echo "[dry-run] ln -sfn ${skill_path} ${link_path}"
        else
          if [[ -d "${link_path}" && ! -L "${link_path}" && -f "${link_path}/.asep-managed" ]]; then
            rm -rf "${link_path}"
          fi
          ln -sfn "${skill_path}" "${link_path}"
          echo "[linked] ${link_path} -> ${skill_path}"
        fi
      fi
    fi
  done
done
