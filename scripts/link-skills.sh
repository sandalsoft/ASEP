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
        if [[ "${DRY_RUN}" == true ]]; then
          echo "[dry-run] cp -R ${skill_path} ${link_path}"
        else
          rm -rf "${link_path}"
          cp -R "${skill_path}" "${link_path}"
          printf 'Managed by ASEP (%s)\n' "${REPO_ROOT}" > "${link_path}/.asep-managed"
          echo "[copied] ${link_path} <- ${skill_path}"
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
