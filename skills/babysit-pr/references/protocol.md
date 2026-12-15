# Coordination protocol

## Loop state

The author keeps `state.json` outside tracked source and writes it before waits, after pushes and after reviewer turns:

- Loop ID, PR URLs and checkouts, head and base SHAs, merge policy (full send or full stop).
- Last meaningful activity and known jobs, process and reviewer session IDs.
- The review ledger (from the `review` skill) with each finding's PR thread ID, rounds used and the round budget.
- CI reruns by head and failure signature, verification results, pending user decisions.
- The convention checks and the published title, body and attachments they were checked against.

New heads or bases, substantive feedback, restarted checks or fixes invalidate agreement; an edited body or attachment invalidates the convention check for it even with the same head. A crashed or unknown job is not complete until reconciled. Recognise old `review-loop` markers so a migration does not duplicate discussions.

## PR comments

Use native tools or the authenticated `gh`/`az` CLI. Recheck refs before posting and remap findings on moved diffs. Keep one summary comment per PR and one comment per finding on its source line.

- Prefix public comments and replies with `[actual model ID, effort] via babysit-pr, on behalf of the PR operator.` Say when a comment relays the reviewer, with reviewer model, effort and SHA in the summary. Never impersonate the user.
- Markers: `<!-- babysit-pr:LOOP_ID summary -->` and `<!-- babysit-pr:LOOP_ID finding:R1 -->`. Save returned IDs and read writes back. After an uncertain response, search for the marker before retrying.
- Replies give the fix SHA and verification, or an evidence-backed disagreement. For an unclear comment, ask a specific question on its thread and raise it in the session; a later answer is new feedback.
- GitHub: a COMMENT review with the summary plus line comments; later, update the summary and reply in threads. Resolve settled threads with GraphQL: list `pullRequest.reviewThreads { id isResolved comments(first:1) { author { login } body } }`, then `resolveReviewThread(input:{threadId})`. When checks pass but `mergeStateStatus` is `BLOCKED`, read `gh api repos/<owner>/<repo>/rules/branches/<base>` before assuming a missing approval.
- Azure: a general summary thread plus source threads with iteration tracking; set settled threads to `fixed` or `closed`.
- Read general comments, line threads and submitted reviews; pending drafts are not actionable. Revalidate unresolved findings against current code instead of discarding them because they predate a push. Superseded CI runs are history.

## Waiting

Wait on events, not a polling loop of your own:

- **T3 Code:** call `watch_pull_request` and end the turn; T3 wakes the thread on CI, review and comment events. A delegated child never watches; it waits on its own processes. Call `unwatch_pull_request` before handing off or finishing.
- **Elsewhere on GitHub:** `gh event listen --resource <PR URL> --event com.github.pull_request.review.submitted.v1,com.github.pull_request.state.changed.v1,com.github.pull_request.head.changed.v1,com.github.pull_request.merge_conflict.v1,com.github.pull_request.check_suite.status.changed.v1 --timeout 30m` returns on the next event (preview; fall back if unavailable). Read the PR state after its "attached" status message, so nothing is missed between the read and the wait. Events can be lost and a timeout exits non-zero: after every return, re-read the full PR state (head, checks, comments, mergeability) and listen again.
- **Fallback:** poll compact status with backoff from about 60 seconds, respecting rate limits.

When an event needs no action: in T3 Code end the turn quietly; elsewhere keep waiting, since nothing will wake the session. Pending checks, unknown mergeability, an early "looks good" and closed threads are not completion. Apply an inactivity window only when the user asked for one. While waiting for a user answer, keep working on everything that does not depend on it.

## Final handshake

1. Read fresh heads, bases, feedback, CI and mergeability; no pushes pending.
2. The reviewer has finished on those SHAs and the published body, and the `review` skill converged. A spent budget with a blocker, or a blocked check, goes to the user.
3. Re-read the host's title and body. Substantive changes restart verification; prose or attachment edits restart the affected convention check.
4. Merge per SKILL.md, only under full send. If auto-merge is armed and could merge during fixes, disable it until the gate passes again.
5. Verify the merged commit message. A generic merge message or missing description is a failed ship: report it, and rewrite published history only with authorization.

## Inspiration

From [OpenAI's PR babysitter](https://github.com/openai/codex/blob/main/.codex/skills/babysit-pr/SKILL.md): CI diagnosis before retries, head-bound accounting and continuation after pushes. From [tstack's babysit-pr](https://github.com/t3dotgg/tstack/blob/b4260d887cf22bd26617cdf86847138577d46414/skills/babysit-pr/SKILL.md): event-driven waiting, quiet turns when nothing needs doing, unwatching on handoff. Kept our cross-provider verification, merge-to-completion default and Azure support.
