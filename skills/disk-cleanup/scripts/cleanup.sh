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
#                   [--code-root DIR]...
# Roots default to ~/.t3/worktrees, ~/.codex/worktrees and ~/conductor/workspaces, or the
# colon-separated DISK_CLEANUP_ROOTS. --root replaces the defaults.
# --code-root (or colon-separated DISK_CLEANUP_CODE_ROOTS) adds the linked worktrees of every
# repository up to 3 levels below DIR, wherever they live (.claude/worktrees, .worktrees, sibling
# folders). Main checkouts are never cleaned.

set -u

DRY=0
IDLE_HOURS=24
DOCKER_AGE=168h
DOCKER=1
ROOTS=()
CODE_ROOTS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --idle-hours) IDLE_HOURS=$2; shift ;;
    --docker-age) DOCKER_AGE=$2; shift ;;
    --no-docker) DOCKER=0 ;;
    --root) ROOTS+=("$2"); shift ;;
    --code-root) CODE_ROOTS+=("$2"); shift ;;
    -h|--help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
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
if [ ${#CODE_ROOTS[@]} -eq 0 ] && [ -n "${DISK_CLEANUP_CODE_ROOTS:-}" ]; then
  IFS=: read -r -a CODE_ROOTS <<< "$DISK_CLEANUP_CODE_ROOTS"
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
  [ -z "$(find "$wt" -mindepth 1 \( -name .git -o "${BUILD[@]}" \) -prune -o -type f -mmin -"$IDLE_MIN" -print -quit 2>/dev/null)" ]
}

# Build output folders in a checkout, NUL-separated. -mindepth 1 keeps the checkout itself out.
build_dirs() {
  local wt=$1 d
  find "$wt" -mindepth 1 -name .git -prune -o -type d \( "${GENERIC[@]}" \) -prune -print0 2>/dev/null
  # .NET output only next to a project file, so tracked bin/ folders survive.
  find "$wt" -mindepth 1 \( -name .git -o "${GENERIC[@]}" \) -prune -o -type d \( -name bin -o -name obj \) -prune -print0 2>/dev/null |
    while IFS= read -r -d '' d; do compgen -G "$(dirname "$d")/*.*proj" >/dev/null && printf '%s\0' "$d"; done
  find "$wt" -mindepth 1 \( -name .git -o "${GENERIC[@]}" \) -prune -o -type d \( -path '*/android/build' -o -path '*/android/app/build' \
    -o -path '*/android/.gradle' -o -path '*/ios/build' \) -prune -print0 2>/dev/null
}

# Checkouts under the agent roots, skipping submodules and checkouts nested in one already listed.
root_checkouts() {
  local root last=""
  for root in "${ROOTS[@]}"; do
    [ -d "$root" ] || continue
    while IFS= read -r git; do
      wt=$(dirname "$git")
      [ -n "$last" ] && case "$wt" in "$last"/*) continue ;; esac
      last=$wt; echo "$wt"
    done < <(find "$root" -maxdepth 4 -name .git \( -type f -o -type d \) -prune -print 2>/dev/null | sort)
  done
}

git_common_dir() {
  local dir
  dir=$(git -C "$1" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) && (cd "$dir" && pwd -P)
}

# Linked worktrees of the main checkouts under the code roots. The main checkouts themselves are skipped.
code_checkouts() {
  local root git
  for root in ${CODE_ROOTS[@]+"${CODE_ROOTS[@]}"}; do
    [ -d "$root" ] || continue
    find "$root" -maxdepth 4 -name .git -type d -prune -print 2>/dev/null | while IFS= read -r git; do
      common=$(cd "$git" && pwd -P)
      git -C "$(dirname "$git")" worktree list --porcelain 2>/dev/null | sed -n 's/^worktree //p' | tail -n +2 |
        # A stale registration may now hold an independent clone: require the same Git repository.
        while IFS= read -r wt; do
          [ -f "$wt/.git" ] && [ "$(git_common_dir "$wt")" = "$common" ] && echo "$wt"
        done
    done
  done
}

cleaned=0; active=0; seen=$'\n'
while IFS= read -r wt; do
  [ -d "$wt" ] || continue
  case "$seen" in *$'\n'"$wt"$'\n'*) continue ;; esac
  seen+="$wt"$'\n'
  if ! is_idle "$wt"; then active=$((active + 1)); continue; fi
  dirs=()
  while IFS= read -r -d '' d; do dirs+=("$d"); done < <(build_dirs "$wt")
  [ ${#dirs[@]} -eq 0 ] && continue
  if [ $DRY = 1 ]; then
    cleaned=$((cleaned + 1))
    log "Would clean $wt:"; printf '    %s\n' "${dirs[@]}"
  else
    failed=0
    for d in "${dirs[@]}"; do rm -rf -- "$d" || { log "Could not remove $d"; failed=$((failed + 1)); }; done
    [ $failed -lt ${#dirs[@]} ] && cleaned=$((cleaned + 1))
    log "Cleaned $wt ($((${#dirs[@]} - failed)) folders$([ $failed -gt 0 ] && echo ", $failed failed"))"
  fi
done < <(root_checkouts; code_checkouts)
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
