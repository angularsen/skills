---
name: council
description: Thorough review by several reviewer models in parallel, chosen for their strengths, merged into one findings ledger. Use for "council", "council review", "thorough review", or when the review skill escalates a risky change (security, auth, payments, data loss, concurrency).
---

# Council

A council is the `review` skill with several reviewers at once. Everything in `review` applies (briefs, rounds, budget, grading, ledger, finishing); this skill only changes who reviews and how their results combine.

## Pick the members

Read `reviewers.yaml` from the `review` skill's folder (or `~/.config/agent-skills/reviewers.yaml`). Default size is 3; honor a number or names the user gives.

1. The highest-ranked available model from each provider other than yours.
2. Fill the remaining seats with the highest-ranked available models tagged for the change (`security`, `ui-ux`, `2d-3d`, `reasoning`, `large-diff`), at most one per family, and never the author's own model.
3. Use each model's `deep` effort.

If fewer models are reachable than seats, run with those and say so; a council of one is just `review`.

## Run

Give every member the same round-1 brief and its own session directory and detached checkout, and start them together with `scripts/reviewer.mjs` from the `review` skill. Triage each result as it arrives: check its findings against the code while the others are still running. Make no edits until every member of the round has returned, so they all review the same head.

## Combine

- Merge findings into one ledger. Findings about the same defect become one entry that lists every member who raised it; a finding raised by several members weighs more when grading.
- Grade, fix and answer as in `review`. In later rounds, send each member its own open findings plus a short list of the fixes; members with nothing open get only the fix list.
- Converged when no blocker or should is open for any member. Disputes follow `review`: a member still disputing a blocker or should after two exchanges makes it the user's decision.

## Report

Put a table in the PR description (or the final report): member model and effort, rounds, findings raised, findings fixed, and each member's final verdict. Never invent a verdict for a member that did not return; write "no verdict".
