#!/usr/bin/env bash
# Set up (or update) this machine's personal agent layer from a clone of angularsen/skills:
#   1. install every skill under skills/ globally for Claude Code and Codex (skills.sh),
#   2. uninstall skills that have moved to archive/,
#   3. write global/AGENTS.md into ~/.claude/CLAUDE.md and ~/.codex/AGENTS.md,
#   4. schedule a weekly update (launchd on macOS, crontab on Linux).
#
# Usage: scripts/bootstrap.sh [install|update|unschedule|status] [--local] [--no-schedule]
#   install     all four steps (default)
#   update      pull the clone if it is clean and on main, then steps 1-3, and prune wrap-up
#               recovery saves older than 7 days (what the schedule runs)
#   --local     install skills from this clone instead of GitHub (to try unpublished changes)
# Run it from a long-lived clone such as ~/dev/my/skills: the schedule calls this file by path.
# Windows: scripts/bootstrap.ps1.

set -euo pipefail

ACTION=install
SOURCE=angularsen/skills
SCHEDULE=1
for arg in "$@"; do
  case "$arg" in
    install|update|unschedule|status) ACTION=$arg ;;
    --local) SOURCE=local ;;
    --no-schedule) SCHEDULE=0 ;;
    *) echo "Unknown argument: $arg" >&2; exit 2 ;;
  esac
done

ROOT=$(cd "$(dirname "$0")/.." && pwd)
SELF="$ROOT/scripts/bootstrap.sh"
AGENTS=(claude-code codex)
LABEL=dev.skills.bootstrap-update
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG_MAC="$HOME/Library/Logs/skills-bootstrap.log"
LOG_LINUX="$HOME/.local/state/skills-bootstrap.log"
[ "$SOURCE" = local ] && SOURCE=$ROOT

say() { printf '\n== %s\n' "$*"; }

# Print the current crontab; nothing when there is none; fail when it cannot be read,
# so a replacement is never written over jobs we could not see.
read_crontab() {
  local out
  if out=$(crontab -l 2>&1); then printf '%s\n' "$out"; return 0; fi
  case "$out" in *"no crontab for"*) return 0 ;; esac
  echo "Cannot read crontab: $out" >&2
  return 1
}

prune_recovery() {
  bash "$ROOT/skills/wrap-up/scripts/save-recovery.sh" --prune
}

check_tools() {
  local missing=0
  for t in git node npx python3; do
    command -v "$t" >/dev/null || { echo "Missing: $t" >&2; missing=1; }
  done
  [ "$missing" = 0 ] || exit 1
  if command -v gh >/dev/null; then
    local v; v=$(gh --version | head -1 | awk '{print $3}')
    if [ "$(printf '%s\n2.99.0\n' "$v" | sort -V | head -1)" != 2.99.0 ]; then
      echo "Warning: gh $v is older than 2.99.0; PR screenshots need 'gh ... --attach'." >&2
    fi
  else
    echo "Warning: gh is not installed; PR skills need it for GitHub." >&2
  fi
}

pull_clone() {
  local branch; branch=$(git -C "$ROOT" symbolic-ref --quiet --short HEAD || true)
  if [ "$branch" = main ] && [ -z "$(git -C "$ROOT" status --porcelain)" ]; then
    git -C "$ROOT" pull --ff-only --quiet && echo "Pulled $ROOT"
  else
    echo "Skipped pull: $ROOT is not a clean checkout of main"
  fi
}

install_skills() {
  say "Installing skills from $SOURCE"
  npx --yes skills add "$SOURCE" --global --agent "${AGENTS[@]}" --skill '*' --yes
}

remove_archived() {
  say "Removing archived skills"
  local names name failed=0
  names=$(python3 "$ROOT/scripts/archived-skills.py")
  if [ -z "$names" ]; then echo "None installed"; return; fi
  for name in $names; do
    npx --yes skills remove "$name" --global --agent "${AGENTS[@]}" --yes || { echo "Failed to remove $name" >&2; failed=1; }
  done
  return "$failed"
}

install_instructions() {
  say "Global instructions"
  python3 "$ROOT/scripts/global-instructions.py" install
}

schedule() {
  say "Weekly update"
  case "$(uname -s)" in
    Darwin)
      mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
      SELF="$SELF" LABEL="$LABEL" LOG="$LOG_MAC" PLIST="$PLIST" python3 - <<'PY'
import os, plistlib
plist = {
    "Label": os.environ["LABEL"],
    "ProgramArguments": ["/bin/bash", os.environ["SELF"], "update"],
    "EnvironmentVariables": {"PATH": os.environ["PATH"]},
    "StartCalendarInterval": {"Weekday": 1, "Hour": 9, "Minute": 0},
    "StandardOutPath": os.environ["LOG"],
    "StandardErrorPath": os.environ["LOG"],
}
with open(os.environ["PLIST"], "wb") as fh:
    plistlib.dump(plist, fh)
PY
      plutil -lint "$PLIST" >/dev/null
      launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
      launchctl bootstrap "gui/$(id -u)" "$PLIST"
      echo "Mondays 09:00, log $LOG_MAC"
      ;;
    Linux)
      mkdir -p "$(dirname "$LOG_LINUX")"
      # Quote for the shell, then escape % which cron would turn into a newline.
      local cmd line
      cmd=$(printf 'PATH=%q /bin/bash %q update >> %q 2>&1' "$PATH" "$SELF" "$LOG_LINUX")
      line="0 9 * * 1 ${cmd//%/\\%} # $LABEL"
      local current; current=$(read_crontab)
      { printf '%s\n' "$current" | grep -v -F -x -e "" | grep -v -E " # ${LABEL//./\\.}\$" || true; echo "$line"; } | crontab -
      echo "Mondays 09:00, log $LOG_LINUX"
      ;;
    *) echo "Use scripts/bootstrap.ps1 on Windows" >&2 ;;
  esac
}

# Every two weeks: count skill usage (counts only) into ~/.agents/metrics, pushed when that is a clone.
usage_snapshot() {
  say "Skill usage"
  # The private metrics repo (override with SKILLS_METRICS_REPO); skipped quietly without access.
  [ -d "$HOME/.agents/metrics" ] || git clone -q "https://github.com/${SKILLS_METRICS_REPO:-angularsen/agent-metrics}" "$HOME/.agents/metrics" 2>/dev/null || true
  python3 "$ROOT/skills/skill-usage/scripts/skill-usage.py" --if-due 14 --publish || echo "skill usage snapshot failed" >&2
}

unschedule() {
  case "$(uname -s)" in
    Darwin) launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true; rm -f "$PLIST" ;;
    Linux) local current; current=$(read_crontab); { printf '%s\n' "$current" | grep -v -F -x -e "" | grep -v -E " # ${LABEL//./\\.}\$" || true; } | crontab - ;;
  esac
  echo "Weekly update removed"
}

case "$ACTION" in
  install)
    check_tools
    case "$ROOT" in */.t3/worktrees/*|*/.codex/worktrees/*)
      [ "$SCHEDULE" = 0 ] || { echo "Run install from a long-lived clone, not an agent worktree ($ROOT), or pass --no-schedule." >&2; exit 1; } ;;
    esac
    install_skills; remove_archived; install_instructions
    [ "$SCHEDULE" = 0 ] || schedule
    ;;
  update)
    prune_recovery; check_tools; pull_clone; install_skills; remove_archived; install_instructions
    usage_snapshot ;;
  unschedule) unschedule ;;
  status)
    npx --yes skills list --global 2>/dev/null || true
    python3 "$ROOT/scripts/global-instructions.py" status
    case "$(uname -s)" in
      Darwin) launchctl print "gui/$(id -u)/$LABEL" >/dev/null 2>&1 && echo "Weekly update: scheduled" || echo "Weekly update: not scheduled" ;;
      Linux) crontab -l 2>/dev/null | grep -q "# $LABEL" && echo "Weekly update: scheduled" || echo "Weekly update: not scheduled" ;;
    esac
    ;;
esac
