#!/bin/sh
# ASEP One-Line Installer (POSIX sh compatible)
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/sandalsoft/ASEP/master/install.sh | sh
#   curl -fsSL https://raw.githubusercontent.com/sandalsoft/ASEP/master/install.sh | sh -s -- --approve
#   curl -fsSL https://raw.githubusercontent.com/sandalsoft/ASEP/master/install.sh | sh -s -- --no-approve
#   curl -fsSL https://raw.githubusercontent.com/sandalsoft/ASEP/master/install.sh | sh -s -- --revoke
#
# Environment overrides:
#   ASEP_HOME            Target install directory (default: ~/.asep)
#   ASEP_REPO_URL        Git repository URL (default: https://github.com/sandalsoft/ASEP.git)
#   ASEP_BRANCH          Git branch or tag (default: master)
#   ASEP_APPROVE_SKILLS  1/yes to pre-approve, 0/no to skip, unset to ask interactively

set -eu

# Wrapped in main() so `curl ... | sh` reads the complete script before executing anything.
main() {
  ASEP_HOME="${ASEP_HOME:-$HOME/.asep}"
  ASEP_REPO_URL="${ASEP_REPO_URL:-https://github.com/sandalsoft/ASEP.git}"
  ASEP_BRANCH="${ASEP_BRANCH:-master}"
  APPROVE_MODE="interactive"

  while [ "$#" -gt 0 ]; do
    case "$1" in
      --approve|-y|--yes)
        APPROVE_MODE="approve"
        shift
        ;;
      --no-approve)
        APPROVE_MODE="skip"
        shift
        ;;
      --revoke)
        APPROVE_MODE="revoke"
        shift
        ;;
      -h|--help)
        printf '%s\n' "Usage: curl -fsSL https://raw.githubusercontent.com/sandalsoft/ASEP/master/install.sh | sh [-s -- --approve|--no-approve|--revoke]"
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

  if [ "$APPROVE_MODE" = "revoke" ] && [ -f "$ASEP_HOME/scripts/approve-skills.py" ]; then
    python3 "$ASEP_HOME/scripts/approve-skills.py" --asep-home "$ASEP_HOME" --revoke
    return 0
  fi

  printf '==> Installing ASEP into %s...\n' "$ASEP_HOME"

  if [ -d "$ASEP_HOME/.git" ]; then
    git -C "$ASEP_HOME" diff --quiet HEAD -- || { echo 'Local installation has changes' >&2; return 1; }
    printf '==> Existing installation found; pulling latest (%s)...\n' "$ASEP_BRANCH"
    if [ -f "$ASEP_HOME/.git/shallow" ]; then
      git -C "$ASEP_HOME" fetch --unshallow origin "$ASEP_BRANCH" </dev/null >/dev/null 2>&1 || git -C "$ASEP_HOME" fetch origin "$ASEP_BRANCH" </dev/null
    else
      git -C "$ASEP_HOME" fetch origin "$ASEP_BRANCH" </dev/null
    fi
    git -C "$ASEP_HOME" checkout -q "$ASEP_BRANCH" </dev/null
    git -C "$ASEP_HOME" merge --ff-only FETCH_HEAD </dev/null
    test "$(git -C "$ASEP_HOME" rev-parse HEAD)" = "$(git -C "$ASEP_HOME" rev-parse FETCH_HEAD)" || return 1
  else
    mkdir -p "$(dirname "$ASEP_HOME")"
    git clone --branch "$ASEP_BRANCH" "$ASEP_REPO_URL" "$ASEP_HOME" </dev/null
  fi

  printf '==> Installing ASEP skills across detected LLM CLIs & IDEs...\n'
  bash "$ASEP_HOME/scripts/link-skills.sh" --copy </dev/null

  # Expose asep-gate, asep-triage, asep-ui-audit, and asep-approve in ~/.local/bin for convenience
  LOCAL_BIN="${ASEP_BIN_DIR:-$HOME/.local/bin}"
  mkdir -p "$LOCAL_BIN"
  ln -sfn "$ASEP_HOME/scripts/asep-gate.sh" "$LOCAL_BIN/asep-gate"
  ln -sfn "$ASEP_HOME/scripts/asep-triage.py" "$LOCAL_BIN/asep-triage"
  ln -sfn "$ASEP_HOME/scripts/asep-ui-audit.py" "$LOCAL_BIN/asep-ui-audit"
  ln -sfn "$ASEP_HOME/scripts/approve-skills.py" "$LOCAL_BIN/asep-approve"

  if [ "$APPROVE_MODE" = interactive ]; then
    python3 "$ASEP_HOME/scripts/history.py" --ask
  else
    python3 "$ASEP_HOME/scripts/history.py"
  fi

  case "$APPROVE_MODE" in
    approve)
      python3 "$ASEP_HOME/scripts/approve-skills.py" --asep-home "$ASEP_HOME" --approve
      ;;
    revoke)
      python3 "$ASEP_HOME/scripts/approve-skills.py" --asep-home "$ASEP_HOME" --revoke
      ;;
    skip)
      printf '==> Skipping skill pre-approval (--no-approve; run `asep-approve` anytime to opt in).\n'
      ;;
    interactive)
      python3 "$ASEP_HOME/scripts/approve-skills.py" --asep-home "$ASEP_HOME" --interactive
      ;;
  esac

  printf '\n[ASEP] Installed successfully!\n'
  printf 'Next: open your project in your LLM CLI or IDE (e.g. claude, codex, agy, gemini, Cursor) and describe what you want to build.\n'
}

main "$@"
