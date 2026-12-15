---
name: wrap-up
description: Close out an agent session. Check for truly outstanding work, recap what remains with recommended next steps, clean up the session's worktrees, changes and temp files, propose learnings, then settle the T3 Code thread. Use for "wrap up", "settle", "we done here?", "all done?", or after a ship/merge leaves nothing open.
---

# Wrap up

End the session so nothing is lost and nothing is left running: either it is truly done and gets cleaned up and settled, or a short recap makes it easy to pick up again.

A wrap-up request authorizes everything below except discarding work, closing PRs or committing learnings; those need the user's choice in step 3 or 5.

## 1. Inventory what this session owns

Act only on what this session created or touched, provable from the session itself: its worktree and branches, processes it started (by recorded PID, task or shell id, after checking the command line), PRs it opened or pushed to, scratchpad and temp files it wrote, PR watches it set. Leave everything else, including other threads' stale worktrees (that is `disk-cleanup`'s job).

Refresh the state from the source before judging it: `git status`, `git log @{upstream}..` (or against the default branch when there is no upstream), live PR state, CI, deploy runs. State remembered from earlier in the session is stale.

## 2. Classify: outstanding or follow-up

**Outstanding** blocks wrap-up:

- uncommitted or unpushed changes worth keeping;
- an open PR this session authored or is driving;
- a decision the user was explicitly asked and has not answered;
- a running deploy, migration, backfill or long job this session started;
- failing CI on this session's PRs.

**Follow-up** never blocks: ideas, nice-to-haves, "could also", polish, and tech debt noticed along the way. List them in the recap; they do not hold the thread open.

Scratch output (build artefacts, logs, screenshots already posted, temp scripts) is neither; it is cleaned up.

If nothing is outstanding, go to step 4.

## 3. Recap and choose

Write the recap so the user can recall the session in 15 seconds weeks from now:

- **What this was:** one sentence on the goal.
- **Where it is:** links to PRs, branches and threads; what is done.
- **Outstanding:** each item, with a recommended next step or a recommended decision (recommendation first, then the alternative).
- **Follow-ups:** a short list, if any.

Then ask with the harness question tool, three options:

1. **Resolve now**: continue working the outstanding items; run wrap-up again when they are done.
2. **Park**: leave the work as is, clean up only scratch output, post the recap as the final message and settle. The recap is how the thread is found and resumed later.
3. **Discard all and wrap up**: save anything recoverable (step 4), then clean up everything this session owns. Open PRs stay open with a short "parked" comment; close them only if the user explicitly says so.

## 4. Clean up

1. **Save what might be wanted later.** Before removing uncommitted changes or unpushed commits, run `scripts/save-recovery.sh <checkout> <label>` from this skill's folder. It writes a bundle of unpushed commits, a patch of tracked changes and a copy of untracked non-ignored files to `~/.agents/wrap-up-trash/<timestamp>-<label>/`, prints the path, and deletes entries older than 7 days. Quote the path in the final message. Scratch output is deleted without saving.
2. Stop the processes this session started, gracefully first, by handle.
3. In T3 Code, `unwatch_pull_request` for every PR this session watches.
4. Remove the session's worktree once it is clean or saved: `git worktree remove <path>`, then `git worktree prune` from the main checkout. Delete local branches that are merged, or that step 1 saved. Never remove a checkout the user works in directly; in a main checkout, restore the files instead (`git restore`, `git clean` limited to the session's untracked files).
5. Delete the session's temp files and scratchpad contents.

## 5. Learnings

Look back over the session for corrections the user gave, instructions they had to repeat, and steps where the agent stalled or the user stepped in. For each one worth keeping, propose the smallest change to the right layer: the repo's `AGENTS.md` or skill for repo conventions, the wiki for company-wide conventions, the personal `global/AGENTS.md` or a skill in `angularsen/skills` for preferences that apply everywhere. Read [references/learnings.md](references/learnings.md) for how to pick the layer and write the change.

Show the proposals as a short list of one-line diffs. Apply only those the user approves; do it in the same session (a commit, or a PR through the repo's normal flow). No proposals is a fine outcome; skip the list then.

## 6. Settle

- **T3 Code:** call `t3_thread_organize` with `settle` as the last tool call, then post a brief receipt: what was cleaned up, where any saved recovery lives, and the recap if the thread was parked. Settle hides the thread and keeps it easy to reopen.
- **Claude Code or Codex alone:** do the same cleanup and post the receipt. Never archive a session in any harness; archived sessions are hard to recover. In Claude Code, suggest a `/rename` that names the work.

If any cleanup step failed, report the blocker and leave the thread unsettled.
