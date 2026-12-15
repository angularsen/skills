#!/usr/bin/env bash
# Save a checkout's unpushed commits, uncommitted changes and untracked files
# before wrap-up discards them, and prune saves older than the retention.
#
# Usage: save-recovery.sh <checkout> [label]
# Env:   WRAP_UP_TRASH (default ~/.agents/wrap-up-trash), WRAP_UP_KEEP_DAYS (default 7)
# Prints the save directory, or nothing when there was nothing to save.
set -euo pipefail

checkout=$(cd "${1:?usage: save-recovery.sh <checkout> [label]}" && pwd)
label=${2:-$(basename "$checkout")}
trash=${WRAP_UP_TRASH:-$HOME/.agents/wrap-up-trash}
keep_days=${WRAP_UP_KEEP_DAYS:-7}

mkdir -p "$trash"
# Prune old saves first, so a failed save below never blocks the cleanup.
find "$trash" -mindepth 1 -maxdepth 1 -type d -mtime +"$keep_days" -exec rm -rf {} +

cd "$checkout"
git rev-parse --is-inside-work-tree >/dev/null

label=$(printf %s "$label" | tr -c 'A-Za-z0-9._-' '-' | cut -c1-60)
dest="$trash/$(date +%Y%m%d-%H%M%S)-$label"
mkdir -p "$dest"
saved=0

branch=$(git symbolic-ref --quiet --short HEAD || echo detached)
head=$(git rev-parse HEAD)
{
  echo "checkout: $checkout"
  echo "branch: $branch"
  echo "head: $head"
  echo "saved: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
} >"$dest/info.txt"

# Unpushed commits: everything on HEAD not on any remote branch.
if [ -n "$(git rev-list -n1 HEAD --not --remotes 2>/dev/null)" ]; then
  git bundle create "$dest/unpushed.bundle" HEAD --not --remotes >/dev/null 2>&1
  echo "restore commits: git fetch $dest/unpushed.bundle HEAD && git switch -c <name> FETCH_HEAD" >>"$dest/info.txt"
  saved=1
fi

# Tracked changes, staged and unstaged, including binaries.
if ! git diff --quiet HEAD --; then
  git diff --binary HEAD -- >"$dest/uncommitted.patch"
  echo "restore changes: git apply $dest/uncommitted.patch" >>"$dest/info.txt"
  saved=1
fi

# Untracked files that are not ignored (ignored files are build output or secrets).
if [ -n "$(git ls-files --others --exclude-standard | head -n1)" ]; then
  git ls-files --others --exclude-standard -z | tar --null -T - -czf "$dest/untracked.tar.gz"
  echo "restore untracked: tar -xzf $dest/untracked.tar.gz -C <checkout>" >>"$dest/info.txt"
  saved=1
fi

if [ "$saved" = 1 ]; then
  echo "$dest"
else
  rm -rf "$dest"
fi
