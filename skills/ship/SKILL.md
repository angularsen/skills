---
name: ship
description: Take finished work all the way to merged - commit, open the PR, independent review, babysit CI and comments, merge, report back and wrap up - involving the user only for decisions that need them. Use for "ship it", "ship and babysit", "full send", "full stop", "open a PR and get it merged".
---

# Ship

Finished work in, merged PR out. The user hands it over and hears back only for a decision that needs them, or when it is done.

## Merge policy

- **Full send** (the default, and what "full send" says explicitly): merge once review and checks pass.
- **Full stop** (only when the user says "full stop", "don't merge", asks to review it first, or asks for a preview or QR build to look at): never merge. Turn off auto-merge and remove the PR from any merge queue as soon as the PR exists, recheck that before every push, and hand back with the PR ready. A merge go-ahead from the user afterwards switches to full send.

Decide the policy before step 1 and pass it to `babysit-pr`.

Neither policy bypasses branch protection, required human approvals or `--admin`. When a required approval is missing, ask for that approval and nothing else.

## When to stop for the user

Stop only for:

1. an irreversible or production-affecting step beyond the merge itself: data migrations or backfills on real data, destructive SQL, anything that costs money;
2. a product or UX choice the request does not settle and the repository's docs do not answer;
3. a disagreement with the reviewer still open after two exchanges, or the review budget spent with a blocker open;
4. changing CI, branch protection or security settings to get the PR through;
5. anything sent outside the team: customers, the public, or a Slack channel the user did not name.

Decide everything else yourself and record the decision in the PR description. Ask with the harness question tool so the thread visibly waits, and keep working on whatever does not depend on the answer.

## Steps

When the repository has a `ship-conventions` skill (or its guidance names one), read it first: its branch naming, check gate, merge command and multi-commit rules replace the defaults below.


1. **Commit.** Use the repository's `commit` skill or convention; otherwise end the message with the `agent-footer` skill's footer.
2. **Prove it.** Run the checks that cover the change and keep the output. For any UI or UX change, capture visual proof per [references/visual-proof.md](references/visual-proof.md), and capture it again for screens that later fixes change.
3. **Review.** Run the `review` skill on the change before opening the PR, so reviewers and bots see a reviewed version. Babysitting continues this review (same session, ledger and round budget); it does not start a new one.
4. **Open the PR** with the repository's `pr` skill; where there is none, use [references/pr-description.md](references/pr-description.md). Attach the visual proof. Open it as ready, not draft, so bots and CI run.
5. **Babysit** with the `babysit-pr` skill: comments, bots, CI, conflicts (via `sync-pr`), re-review, merge under the policy above. Companion PRs merge in contract order (for example backend before UI).
6. **Human review, only when asked (full stop).** Hand back the PR link and the preview link or QR code (for native apps, state whether the change needs a store build or ships over the air). Merge on their go, via the `babysit-pr` finish.
7. **Report back.** After the last step (merge, or deploy when the user asked for one), post where the user asked to hear: the session reply, and the Slack thread when they named one (with the `slack-voice` skill). Deploying is the repository's own skill and runs only when asked ("ship and deploy").
8. **Wrap up** with the `wrap-up` skill once nothing is left open.

## Report

The PR link, the merge commit, review summary (reviewer model, rounds, author decisions), checks, and anything left for the user. Keep it to a few lines; the PR holds the detail.
