#!/bin/sh
# ASEP One-Line Installer (POSIX sh compatible)
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/sandalsoft/ASEP/master/install.sh | sh
#   curl -fsSL https://raw.githubusercontent.com/sandalsoft/ASEP/master/install.sh | sh -s -- my-new-app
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
  INIT_PROJECT=""

  while [ "$#" -gt 0 ]; do
    case "$1" in
      -h|--help)
        printf '%s\n' "Usage: curl -fsSL https://raw.githubusercontent.com/sandalsoft/ASEP/master/install.sh | sh [-s -- <project-dir>]"
        return 0
        ;;
      *)
        INIT_PROJECT="$1"
        shift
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

  if [ -n "$INIT_PROJECT" ]; then
    mkdir -p "$INIT_PROJECT"
    if [ ! -d "$INIT_PROJECT/.git" ]; then
      git -C "$INIT_PROJECT" init -q </dev/null
    fi
    printf '==> Initialized project repository at %s\n' "$INIT_PROJECT"
  fi

  printf '\n[ASEP] Installed successfully!\n'
  if [ -n "$INIT_PROJECT" ]; then
    printf 'Next: cd %s && open your LLM CLI (e.g. claude) and describe what you want to build.\n' "$INIT_PROJECT"
  else
    printf 'Next: mkdir my-app && cd my-app && git init, then open your LLM CLI and describe what you want to build.\n'
  fi
}

main "$@"
