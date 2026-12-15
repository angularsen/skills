---
name: babysit-pr
description: Babysit existing PRs to completion (squash-merged with their title and description) through comment fixes, independent review, CI, conflicts and mergeability, without involving the user except for genuine decisions. Use for "babysit PR", "babysit this PR to completion", "shepherd these PRs", or "review and fix these PRs". Infer PRs from the session or current branch. Do not start merely because a PR was created.
---

# Babysit PR

Accept PR URLs or numbers, or infer them from the session or current branch. Related PRs (for example backend and UI) are babysat together. Review-only or CI-only requests stay within that scope.

The author coordinates and makes every change. Independent review comes from the `review` skill (or `council`). No recursive babysitters or competing writers.

**Babysitting means to completion.** Drive the PR to a squash merge without asking for approval, re-review or progress check-ins. Involve the user only for a decision only they can make (the list in the `ship` skill: production-affecting steps, unsettled product choices, an unresolved reviewer dispute, CI or protection changes, messages outside the team). Stop at a handoff instead of merging only under **full stop**, as the `ship` skill defines it: the user says "full stop", "don't merge" or "until ready for my review", or asks for a preview or QR build to look at. Turn off auto-merge and queueing as soon as that is known, recheck before every push, and merge only on the user's go-ahead.

## Start

1. Read user instructions and repository guidance from the PR head checkout, including a `ship-conventions` skill when the repository has one (its merge rules win). A babysit request covers PR comments and replies, scoped fixes, commits and pushes, CI reruns, syncing with the base (`sync-pr`) and the final squash merge. It does not cover bypassing required approvals or branch policies, rewriting others' commits, unrelated changes, deploying, or messaging outside the PRs. Babysitting that the model started on its own, without a user request, ends at a handoff.
2. Read the PRs' heads, bases, published feedback, checks and mergeability. Resume existing loop state and comment markers rather than starting over. Stop on merged or closed PRs and report their real state.
3. Record the merge policy. Under full stop, turn off auto-merge and remove the PR from any merge queue now, before any other work.
4. Read [references/protocol.md](references/protocol.md) for loop state, PR comments, waiting and the final handshake, and [references/conventions.md](references/conventions.md) to derive the convention checks from the repository's guidance.

## Work the loop

Repeat until converged:

1. **Comments.** Read every open comment and thread. Fix valid ones. Ask on the thread about an unclear one, tell the user in the session, and carry on with everything else. The user's own PR comments are their instructions; one that conflicts with the brief is a user decision.
2. **Review.** Run the `review` skill on the PR (round budget, grading and ledger live there). Continue the review `ship` started, if any: same reviewer session, ledger and rounds used. Send each later round the fixes for newly addressed comments too.
3. **Change.** Make the agreed changes, test, commit, push, reply.
4. **Resolve.** Resolve each thread once it is settled: the reviewer verified the fix, or the reasoning for a rejected or author-decided finding is posted on it. This includes threads from people and bots when the reply names the fix commit and the fix does what was asked. Leave open a thread that holds a question, a disagreement, a partial fix or a pending user decision.
5. **Visual proof.** If the PR changes UI, its before/after images must show the current head: add them, or recapture screens a fix changed, per the `ship` skill's visual-proof reference.

**Converged:** no unaddressed comments and the `review` skill converged. Only nits or subjective preferences left also counts; record why. A concrete unmet documented convention is not a nit.

- **CI:** read failed-job logs on the current head. Fix failures this PR caused. Rerun transient or flaky failures at most three times per head and failure signature. Never weaken checks or change unrelated code to get green.
- **Base moved:** when the PR is behind with conflicts, behind where branch rules require it, or the base changed the same files or concepts, run `sync-pr`. A REWORK, CLOSE or DECIDE verdict from it goes to the user. Otherwise leave a mergeable PR alone.
- After each push, resume watching CI and comments and send the fixes to the same reviewer. Refresh the PR body when behaviour, scope or verification changed. Stop for a blocker, or after three attempts at the same issue without progress.

## Finish

Default finish: squash-merged with the PR's own title and description.

1. **Gate:** review converged on the current head and published body; required checks pass; mergeable; no unresolved review thread (rulesets can block merge on them even when checks pass); no review job or user decision pending. Re-read the host's title and body after the last fix and update them if behaviour, scope or verification changed.
2. **Order:** merge companion PRs in contract order and wait for each before the next.
3. **Squash with the host's message.** GitHub: `gh pr merge <n> --squash --match-head-commit <reviewed SHA>` without a subject or body, so the repository's squash settings compose it (they should be set to PR title and description). Azure via CLI or API: pass `--squash` and the `Merged PR <id>: <title>` plus description message explicitly. A plain merge commit is a failed ship. Repository merge rules take precedence.
4. **Verify** that the commit on the target branch carries the title and description and that the PR shows merged.

A missing required human approval is the one thing to ask for; agent agreement never replaces it. Under full stop, stop at the gate and hand back. Report PR links, merge commit, reviewed SHAs, review summary, fixes and verification, and author decisions.
