#!/usr/bin/env bash
# Reclaim disk from idle agent worktrees and Docker on macOS or Linux. Safe to run unattended.
#
# Worktrees: in Git checkouts under the roots that have been idle for --idle-hours (neither the Git
# index nor any non-build file changed), delete rebuildable build output only: node_modules, .next,
# .turbo, .expo, .cxx, Pods, .NET bin/obj next to a project file, and ios/android build folders.
# Source, Git data and uncommitted changes are never touched.
#
# Docker (when the daemon answers): images no container uses and build cache, both older than
# --docker-age. Containers, running or stopped, and volumes are never removed.
#
# Usage: cleanup.sh [--dry-run] [--idle-hours N] [--docker-age 168h] [--no-docker] [--root DIR]...
# Roots default to ~/.t3/worktrees, ~/.codex/worktrees and ~/conductor/workspaces, or the
# colon-separated DISK_CLEANUP_ROOTS. --root replaces the defaults.

set -u

DRY=0
IDLE_HOURS=24
DOCKER_AGE=168h
DOCKER=1
ROOTS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --idle-hours) IDLE_HOURS=$2; shift ;;
    --docker-age) DOCKER_AGE=$2; shift ;;
    --no-docker) DOCKER=0 ;;
    --root) ROOTS+=("$2"); shift ;;
    -h|--help) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

if [ ${#ROOTS[@]} -eq 0 ]; then
  if [ -n "${DISK_CLEANUP_ROOTS:-}" ]; then
    IFS=: read -r -a ROOTS <<< "$DISK_CLEANUP_ROOTS"
  else
    ROOTS=("$HOME/.t3/worktrees" "$HOME/.codex/worktrees" "$HOME/conductor/workspaces")
  fi
fi

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*"; }
free_kb() { df -k "$HOME" | awk 'NR==2{print $4}'; }
free_human() { df -h "$HOME" | awk 'NR==2{print $4}'; }
with_timeout() {
  local secs=$1; shift
  if command -v timeout >/dev/null; then timeout "$secs" "$@"; else perl -e 'alarm shift; exec @ARGV' "$secs" "$@"; fi
}

LOCK="${TMPDIR:-/tmp}/disk-cleanup.lock"
if ! mkdir "$LOCK" 2>/dev/null; then
  # A lock older than a day is left over from a killed run.
  if [ -n "$(find "$LOCK" -maxdepth 0 -mmin +1440 2>/dev/null)" ]; then rmdir "$LOCK" && mkdir "$LOCK"
  else log "Another cleanup is running, skipping"; exit 0; fi
fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

IDLE_MIN=$((IDLE_HOURS * 60))
before=$(free_kb)
log "Start$([ $DRY = 1 ] && echo ' (dry run)'), free: $(free_human)"

# Directories that are build output wherever they appear.
GENERIC=(-name node_modules -o -name .next -o -name .turbo -o -name .expo -o -name .cxx -o -name Pods)
# Everything skipped when looking for recent work.
BUILD=("${GENERIC[@]}" -o -name bin -o -name obj -o -name build -o -name .gradle)

# A checkout is idle when neither its Git index nor any non-build file changed recently.
is_idle() {
  local wt=$1 gitdir index
  if [ -f "$wt/.git" ]; then gitdir=$(sed -n 's/^gitdir: //p' "$wt/.git"); else gitdir="$wt/.git"; fi
  index="$gitdir/index"
  [ -f "$index" ] && [ -n "$(find "$index" -mmin -"$IDLE_MIN" 2>/dev/null)" ] && return 1
  [ -z "$(find "$wt" \( -name .git -o "${BUILD[@]}" \) -prune -o -type f -mmin -"$IDLE_MIN" -print -quit 2>/dev/null)" ]
}

build_dirs() {
  local wt=$1
  find "$wt" -name .git -prune -o -type d \( "${GENERIC[@]}" \) -prune -print 2>/dev/null
  # .NET output only next to a project file, so tracked bin/ folders survive.
  find "$wt" \( -name .git -o "${GENERIC[@]}" \) -prune -o -type d \( -name bin -o -name obj \) -prune -print 2>/dev/null |
    while IFS= read -r d; do compgen -G "$(dirname "$d")/*.*proj" >/dev/null && echo "$d"; done
  find "$wt" \( -name .git -o "${GENERIC[@]}" \) -prune -o -type d \( -path '*/android/build' -o -path '*/android/app/build' \
    -o -path '*/android/.gradle' -o -path '*/ios/build' \) -prune -print 2>/dev/null
}

cleaned=0; active=0
for root in "${ROOTS[@]}"; do
  [ -d "$root" ] || continue
  last=""
  while IFS= read -r git; do
    wt=$(dirname "$git")
    # Skip submodules and nested checkouts inside a checkout already handled.
    [ -n "$last" ] && case "$wt" in "$last"/*) continue ;; esac
    last=$wt
    if ! is_idle "$wt"; then active=$((active + 1)); continue; fi
    dirs=$(build_dirs "$wt")
    [ -z "$dirs" ] && continue
    cleaned=$((cleaned + 1))
    if [ $DRY = 1 ]; then
      log "Would clean $wt:"; echo "$dirs" | sed 's/^/    /'
    else
      echo "$dirs" | while IFS= read -r d; do rm -rf "$d"; done
      log "Cleaned $wt ($(echo "$dirs" | wc -l | tr -d ' ') folders)"
    fi
  done < <(find "$root" -maxdepth 4 -name .git \( -type f -o -type d \) -prune -print 2>/dev/null | sort)
done
log "Checkouts: $cleaned $([ $DRY = 1 ] && echo 'to clean' || echo cleaned), $active active"

if [ $DOCKER = 1 ] && command -v docker >/dev/null; then
  if with_timeout 20 docker info >/dev/null 2>&1; then
    if [ $DRY = 1 ]; then
      log "Would prune unused Docker images and build cache older than $DOCKER_AGE"
    else
      with_timeout 1800 docker image prune -a -f --filter "until=$DOCKER_AGE" | tail -1
      with_timeout 1800 docker builder prune -f --filter "until=$DOCKER_AGE" | tail -1
    fi
  else
    log "Docker is not responding, skipped"
  fi
fi

log "Done, freed $(( ($(free_kb) - before) / 1048576 )) GB, free: $(free_human)"
