---
name: sync-pr
description: Bring a PR or feature branch up to date with its base branch and step back to judge whether it still makes sense, given what changed since the last sync. Use for "sync PR", "update with main", "rebase this", "is this PR still right?", a PR that is behind or has conflicts, or "squash this branch".
---

# Sync PR

Update the idea, not just the branch. A clean merge does not prove the PR still belongs. Adapted from tstack's [`modernize`](https://github.com/t3dotgg/tstack/blob/b4260d887cf22bd26617cdf86847138577d46414/skills/modernize/SKILL.md); the squash step comes from the archived `squash-branch`.

A sync request authorizes updating the PR's own branch, including a force-with-lease push when the repository rebases. It does not authorize merging, closing or retargeting the PR.

## 1. What changed since the last sync

1. Use a disposable worktree when the active checkout is dirty or in use. Fetch, record the remote PR head SHA and the base SHA, and find the last sync point: the merge base, or the most recent base merge on the branch.
2. Start from the remote PR head. If you have local commits, the remote head must be an ancestor of them (`git merge-base --is-ancestor <remote head> HEAD`); otherwise integrate the missing remote commits first. Never drop commits you do not have locally.
3. Read the PR's goal, review threads and full diff.
4. List what landed on the base since the last sync: commits and merged PRs. Highlight those that touch the PR's files, and those that touch the same **concepts** in other files: the same API, type, table, setting, skill or behaviour.

## 2. Bring the branch up to date

Follow the repository's convention: merge the base into the branch where PRs are squash-merged, rebase where history is kept linear. When the repository says nothing, merge.

- Resolve conflicts preserving both sides' intent and the base's newer invariants. A conflict that reveals a clash of designs is a REWORK signal, not something to paper over.
- Stacked on a parent that has since been squash-merged: build the merge from the base plus only the PR's own commits, so files the parent later replaced (renamed migrations, moved tests) don't come back.
- Changed submodules are separate repositories: update them deepest-first, then record the parent's gitlinks.
- Run the checks that cover the touched area. After a rebase, compare with `git range-diff` that each commit still does what it did.
- Push to the PR's own remote and branch, naming both. After a rebase, push with `--force-with-lease=<branch>:<remote head SHA recorded in step 1>`, never plain `--force`. When a squash was requested, do not push yet: push once after the squash.

## 3. Step back: verdict

- **CONTINUE:** the goal and approach still fit. Done.
- **REWORK:** the goal still holds, but the base changed the right approach: the problem was partly solved elsewhere, an API or schema moved, or landing this would create two ways to do the same thing. Propose the smallest rewrite.
- **CLOSE:** solved elsewhere, obsolete, or no longer worth it. Cite the evidence.
- **DECIDE:** what landed raises a question the user or team must answer. Write the decision with options and a recommendation; for a team decision, offer to start the discussion where the team has it (issue, PR comment or Slack).

CONTINUE needs no one. For REWORK, CLOSE and DECIDE, stop after step 2 (or before pushing, if the update itself would bake in the wrong design) and hand back. A request that already asked for rework authorizes doing it.

## Report

Fifteen seconds to read: what this PR is, where it stands, what changed on the base that matters, the verdict with its reason, and the next step. Link the PR.

## Squash (only on request)

When asked to squash, after step 2: create a backup ref `backup/<branch>-<timestamp>`, `git reset --soft <base SHA>`, commit with a message describing the whole change (keep contributors' co-author credit), then verify that `HEAD^` is the base SHA, that `<base>..HEAD` is one commit, and that `git rev-parse HEAD^{tree}` equals the backup's tree. Publish once, with the explicit lease on the remote head recorded in step 1 (the step 2 update was not pushed). Never squash the default branch, a protected branch, or a branch another worktree has checked out.
