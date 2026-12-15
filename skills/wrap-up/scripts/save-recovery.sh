#!/usr/bin/env bash
# Save a checkout's unpushed commits, staged and unstaged changes and untracked files
# before wrap-up discards them, and prune saves older than the retention.
#
# Usage: save-recovery.sh <checkout> [label]   save, then prune
#        save-recovery.sh --prune               prune only
# Env:   WRAP_UP_TRASH (default ~/.agents/wrap-up-trash), WRAP_UP_KEEP_DAYS (default 7)
#
# Prints the save directory, or nothing when there was nothing to save. Exits non-zero
# if any part of the save failed; then nothing may be discarded.
# Ignored files are not saved: they are build output, caches or local secrets.
# Exits 3 without saving when a submodule has uncommitted or unpushed work.
set -euo pipefail

trash=${WRAP_UP_TRASH:-$HOME/.agents/wrap-up-trash}
keep_days=${WRAP_UP_KEEP_DAYS:-7}

prune() {
  [ -d "$trash" ] || return 0
  find "$trash" -mindepth 1 -maxdepth 1 -type d -mtime +"$keep_days" -exec rm -rf {} +
}

if [ "${1:-}" = --prune ]; then
  prune
  exit 0
fi

checkout=$(cd "${1:?usage: save-recovery.sh <checkout> [label] | --prune}" && pwd)
label=${2:-$(basename "$checkout")}
label=$(printf %s "$label" | tr -c 'A-Za-z0-9._-' '-' | cut -c1-60)

cd "$checkout"
git rev-parse --is-inside-work-tree >/dev/null

# Submodule edits are not in the parent's patches; refuse rather than let a removal lose them.
dirty_subs=$(git submodule foreach --quiet --recursive 'if [ -n "$(git status --porcelain)" ] || [ -n "$(git rev-list -n1 HEAD --not --remotes)" ]; then echo "$displaypath"; fi')
if [ -n "$dirty_subs" ]; then
  echo "save-recovery: submodules with unsaved work, keep this checkout: $dirty_subs" >&2
  exit 3
fi

mkdir -p "$trash"
dest=$(mktemp -d "$trash/$(date +%Y%m%d-%H%M%S)-$label.XXXXXX")
# On any failure keep what was written, so a partial save is never mistaken for none.
trap 'echo "save-recovery: failed; partial save kept in $dest" >&2' ERR
saved=0

{
  echo "checkout: $checkout"
  echo "branch: $(git symbolic-ref --quiet --short HEAD || echo detached)"
  echo "head: $(git rev-parse HEAD)"
  echo "saved: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
} >"$dest/info.txt"

# Unpushed commits: everything on HEAD that no remote branch has.
unpushed=$(git rev-list -n1 HEAD --not --remotes)
if [ -n "$unpushed" ]; then
  git bundle create "$dest/unpushed.bundle" HEAD --not --remotes 2>/dev/null
  git bundle verify "$dest/unpushed.bundle" >/dev/null 2>&1
  echo "restore commits: git fetch '$dest/unpushed.bundle' HEAD && git switch -c <name> FETCH_HEAD" >>"$dest/info.txt"
  saved=1
fi

# Staged and unstaged changes are saved separately: a file can differ in both.
if ! git diff --cached --quiet; then
  git diff --cached --binary >"$dest/staged.patch"
  echo "restore staged: git apply --index '$dest/staged.patch'" >>"$dest/info.txt"
  saved=1
fi
if ! git diff --quiet; then
  git diff --binary >"$dest/unstaged.patch"
  echo "restore unstaged (after staged): git apply '$dest/unstaged.patch'" >>"$dest/info.txt"
  saved=1
fi

# Untracked files that are not ignored.
untracked=$(git ls-files --others --exclude-standard -z | tr '\0' '\n')
if [ -n "$untracked" ]; then
  git ls-files --others --exclude-standard -z >"$dest/.untracked-list"
  tar --null -T "$dest/.untracked-list" -czf "$dest/untracked.tar.gz"
  rm -f "$dest/.untracked-list"
  tar -tzf "$dest/untracked.tar.gz" >/dev/null
  echo "restore untracked: tar -xzf '$dest/untracked.tar.gz' -C <checkout>" >>"$dest/info.txt"
  saved=1
fi

trap - ERR
if [ "$saved" = 1 ]; then
  echo "$dest"
else
  rm -rf "$dest"
fi
prune
