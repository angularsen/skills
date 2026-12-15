#!/bin/bash
# Helpers for case setup scripts. Commits are deterministic (fixed author,
# committer and clock), so a case builds the same SHAs on every run.
set -euo pipefail

export GIT_AUTHOR_NAME="Bench Author" GIT_AUTHOR_EMAIL="author@example.com"
export GIT_COMMITTER_NAME="Bench Author" GIT_COMMITTER_EMAIL="author@example.com"
export GIT_CONFIG_NOSYSTEM=1
BENCH_CLOCK=${BENCH_CLOCK:-1767225600}

# new_repo <dir> [initial-branch]
new_repo() {
  mkdir -p "$1"
  git -C "$1" init -q -b "${2:-main}"
  git -C "$1" config user.name "Bench Author"
  git -C "$1" config user.email "author@example.com"
  git -C "$1" config merge.conflictStyle merge
  git -C "$1" config commit.gpgsign false
  git -C "$1" config core.autocrlf false
}

# commit_all <message>: stage everything in the current repo and commit.
commit_all() {
  BENCH_CLOCK=$((BENCH_CLOCK + 3600))
  git add -A
  GIT_AUTHOR_DATE="@$BENCH_CLOCK +0000" GIT_COMMITTER_DATE="@$BENCH_CLOCK +0000" \
    git commit -q -m "$1"
}

# start_merge <branch>: merge <branch> into the current branch; a conflict is expected.
start_merge() {
  if git merge --no-ff --no-edit "$1" >/dev/null 2>&1; then
    echo "setup error: merge of $1 did not conflict" >&2
    exit 1
  fi
}

# put <path>: write stdin to <path>, creating parent folders.
put() {
  mkdir -p "$(dirname "$1")"
  cat > "$1"
}
