#!/bin/sh
# ASEP One-Line Installer (POSIX sh compatible)
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/sandalsoft/ASEP/master/install.sh | sh
#
# Environment overrides:
#   ASEP_HOME      Target install directory (default: ~/.asep)
#   ASEP_REPO_URL  Git repository URL (default: https://github.com/sandalsoft/ASEP.git)
#   ASEP_BRANCH    Git branch or tag (default: master)

set -eu

# Wrapped in main() so `curl ... | sh` reads the complete script before executing anything.
main() {
  ASEP_HOME="${ASEP_HOME:-$HOME/.asep}"
  ASEP_REPO_URL="${ASEP_REPO_URL:-https://github.com/sandalsoft/ASEP.git}"
  ASEP_BRANCH="${ASEP_BRANCH:-master}"

  while [ "$#" -gt 0 ]; do
    case "$1" in
      -h|--help)
        printf '%s\n' "Usage: curl -fsSL https://raw.githubusercontent.com/sandalsoft/ASEP/master/install.sh | sh"
        return 0
        ;;
      *)
        printf '[ASEP] Error: unknown option "%s"\n' "$1" >&2
        return 1
        ;;
    esac
  done

  for cmd in git bash python3; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
      printf '[ASEP] Error: required command "%s" not found in PATH.\n' "$cmd" >&2
      return 1
    fi
  done

  printf '==> Installing ASEP into %s...\n' "$ASEP_HOME"

  if [ -d "$ASEP_HOME/.git" ]; then
    printf '==> Existing installation found; pulling latest (%s)...\n' "$ASEP_BRANCH"
    git -C "$ASEP_HOME" fetch --depth 1 origin "$ASEP_BRANCH" </dev/null >/dev/null 2>&1 || git -C "$ASEP_HOME" fetch origin "$ASEP_BRANCH" </dev/null
    git -C "$ASEP_HOME" checkout -q "$ASEP_BRANCH" </dev/null 2>/dev/null || true
    git -C "$ASEP_HOME" merge --ff-only FETCH_HEAD </dev/null >/dev/null 2>&1 || git -C "$ASEP_HOME" pull --ff-only </dev/null
  else
    mkdir -p "$(dirname "$ASEP_HOME")"
    git clone --depth 1 --branch "$ASEP_BRANCH" "$ASEP_REPO_URL" "$ASEP_HOME" </dev/null
  fi

  printf '==> Linking ASEP skills across detected LLM CLIs & IDEs...\n'
  bash "$ASEP_HOME/scripts/link-skills.sh" </dev/null

  # Expose asep-gate and asep-triage in ~/.local/bin for convenience
  LOCAL_BIN="${ASEP_BIN_DIR:-$HOME/.local/bin}"
  mkdir -p "$LOCAL_BIN"
  ln -sfn "$ASEP_HOME/scripts/asep-gate.sh" "$LOCAL_BIN/asep-gate"
  ln -sfn "$ASEP_HOME/scripts/asep-triage.py" "$LOCAL_BIN/asep-triage"

  printf '\n[ASEP] Installed successfully!\n'
  printf 'Next: open your project in your LLM CLI or IDE (e.g. claude, codex, gemini, Cursor) and describe what you want to build.\n'
}

main "$@"
