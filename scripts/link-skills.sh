#!/usr/bin/env bash
set -euo pipefail

# Symlinks all ASEP skills from this repository into vendor-specific skill directories.
# Usage:
#   ./scripts/link-skills.sh [--dry-run] [--unlink] [--target <dir>]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SKILLS_SRC="${REPO_ROOT}/skills"

DRY_RUN=false
UNLINK=false
CUSTOM_TARGETS=()

DEFAULT_TARGETS=(
  "${HOME}/.claude/skills"
  "${HOME}/.codex/skills"
  "${HOME}/.gemini/skills"
  "${HOME}/.cursor/skills"
  "${HOME}/.agents/skills"
)

while [[ $# -gt 0 ]]; do
  case "$1" in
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
      echo "Usage: $0 [--dry-run] [--unlink] [--target <dir>]"
      echo "Links skills from ${SKILLS_SRC} into vendor skill directories."
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

if [[ ${#CUSTOM_TARGETS[@]} -gt 0 ]]; then
  TARGETS=("${CUSTOM_TARGETS[@]}")
else
  TARGETS=("${DEFAULT_TARGETS[@]}")
fi

for target_dir in "${TARGETS[@]}"; do
  parent_dir="$(dirname "${target_dir}")"
  if [[ ${#CUSTOM_TARGETS[@]} -eq 0 && ! -d "${parent_dir}" && "${target_dir}" != "${HOME}/.agents/skills" ]]; then
    echo "[skip] ${target_dir} (vendor folder ${parent_dir} not found; pass --target to force)"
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
      fi
    else
      if [[ -e "${link_path}" && ! -L "${link_path}" ]]; then
        echo "[warn] ${link_path} exists and is not a symlink; skipping."
        continue
      fi
      if [[ "${DRY_RUN}" == true ]]; then
        echo "[dry-run] ln -sfn ${skill_path} ${link_path}"
      else
        ln -sfn "${skill_path}" "${link_path}"
        echo "[linked] ${link_path} -> ${skill_path}"
      fi
    fi
  done
done
