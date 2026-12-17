---
name: wrap-up
description: Close out an agent session. Check for truly outstanding work, recap what remains with recommended next steps, clean up the session's worktrees, changes and temp files, propose learnings, then settle the T3 Code thread. Use for "wrap up", "settle", "we done here?", "all done?", or after a ship/merge leaves nothing open.
---

# Wrap up

End the session so nothing is lost and nothing is left running: either it is truly done and gets cleaned up and settled, or a short recap makes it easy to pick up again.

A wrap-up request authorizes everything below except discarding work, closing PRs, stopping remote jobs and committing learnings; those need the user's choice in steps 3 and 5.

## 1. Inventory what this session owns

Ownership needs evidence from the session itself: the worktree or branch it created, processes it started (by recorded PID, task or shell id, after checking the command line), PRs it opened or pushed to, files it created, PR watches it set. A file the session edited in a checkout that already had other changes, or that someone else edited after it, is **mixed**: only the session's own hunks are its to discard, and when they can't be told apart, the file is left as it is. Everything else, including other threads' stale worktrees, is left alone (that is `disk-cleanup`'s job).

Refresh the state from the source before judging it: `git status`, `git log @{upstream}..` (or against the default branch when there is no upstream), live PR state, CI, deploy runs. State remembered from earlier in the session is stale.

## 2. Classify

- **Outstanding** blocks wrap-up: uncommitted or unpushed changes worth keeping; an open PR this session authored or is driving; a decision the user was explicitly asked and has not answered; a running deploy, migration, backfill or long job this session started; failing CI on this session's PRs.
- **Follow-up** never blocks: ideas, nice-to-haves, polish, tech debt noticed along the way.
- **Scratch** is neither: build output, logs, screenshots already posted, temp scripts and notes. It is deleted, never saved.

## 3. Recap and choose

Write the recap whenever there is anything outstanding or any follow-up, so the user can recall the session in 15 seconds weeks from now:

- **What this was:** one sentence on the goal.
- **Where it is:** links to PRs, branches and threads; what is done.
- **Outstanding:** each item, with a recommended next step or decision (recommendation first, then the alternative).
- **Follow-ups:** a short list.

With nothing outstanding, the recap is just the follow-ups (or nothing) and wrap-up continues to step 4. With anything outstanding, ask with the harness question tool:

1. **Resolve now:** keep working on the outstanding items, then run wrap-up again. Stop here.
2. **Park:** leave the work and running jobs as they are, clean up only scratch, and post the recap in the receipt so the thread can be resumed.
3. **Discard all:** save what is recoverable, then remove everything this session owns. Open PRs stay open with a short "parked" comment, and remote jobs keep running and are listed in the receipt; close or stop them only when the user says so.

## 4. Clean up

Run one destructive action per command (one removal, one deletion, one script run), so a denied call blocks only that step and the receipt can name it.

Every branch:

1. Delete scratch, so it is not swept into a recovery save. That includes the session's files in the harness scratchpad, which settling does not clear; worktrees in it are handled below. If the harness denies a deletion, do not retry it: list the path and its size in the receipt, and suggest a permission rule that allows deleting under the session's scratchpad.
2. Run `scripts/save-recovery.sh --prune` from this skill's folder; it deletes recovery folders older than 7 days. The weekly bootstrap update prunes too.

**Done** (nothing outstanding):

3. Stop the processes this session started, gracefully first, by handle. In T3 Code, `unwatch_pull_request` for every PR it watches.
4. Remove a session-owned worktree that is clean and whose branch is merged or pushed (`git worktree remove <path>`, then `git worktree prune` from the main checkout). Keep any other and name it in the receipt.

**Park:** nothing beyond steps 1–2. Processes, watches, worktrees and files stay so the work can resume; the receipt lists them.

**Discard all:**

3. Stop the processes this session started and unwatch its PRs first, so nothing writes to a checkout after it is saved.
4. For each checkout with session changes or unpushed commits, run `scripts/save-recovery.sh <checkout> <label>`. It saves unpushed commits as a bundle, staged and unstaged changes as separate patches, and untracked non-ignored files as a tarball under `~/.agents/wrap-up-trash/`, prints the folder, and exits non-zero on any failure, including uncommitted or unpushed work inside a submodule. On failure, stop and report; discard nothing and keep that checkout. Ignored files are not saved: they are build output, caches or local secrets.
5. Remove a worktree only if the session created it and every change and unpushed commit in it is the session's own; check `git status` again first, and if anything changed since the save, save again. Use `git worktree remove --force <path>` when step 4 printed a folder for it, plain `git worktree remove <path>` when it was already clean, then `git worktree prune`. Delete its local branches that are merged or saved.
6. In a checkout the user also works in, revert only the session's own files and hunks (`git restore --staged --worktree -- <paths>`, `git clean -f -- <paths>` for files it created) and leave mixed files as they are.

## 5. Learnings

Look back over the session for corrections the user gave, instructions they had to repeat, and steps where the agent stalled or the user stepped in. For each worth keeping, propose the smallest change to the right layer: the repo's `AGENTS.md` or skill for repo conventions, the wiki for company-wide conventions, the personal `global/AGENTS.md` or a skill in `angularsen/skills` for preferences that apply everywhere. Read [references/learnings.md](references/learnings.md) for how to pick the layer and write the change.

Show the proposals as one-line diffs in the same question as step 3 when there is one, otherwise in their own question, and apply only the ones the user approves (a commit, or a PR through the repo's normal flow). With no proposals, skip this step. Learnings are offered on every branch except resolve now.

## 6. Settle

Post a brief receipt: what was cleaned up, the recovery folder if any, what was kept and why, running jobs, and the recap when there is one.

- **T3 Code:** call `t3_thread_organize` with `settle` as the last tool call. Settle hides the thread and keeps it easy to reopen.
- **Claude Code or Codex alone:** the receipt is the end. In Claude Code, suggest a `/rename` that names the work.

Never archive a session in any harness; archived sessions are hard to recover. If a cleanup step failed, report it and leave the thread unsettled.
