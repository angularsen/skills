---
name: review
description: Independent code review by one agent from another provider, run in rounds with a budget and a findings ledger until it converges. Use for "review this", "get an independent review", before calling work ready, on local changes or a PR, and when babysit-pr or ship needs a review. Escalates to council for risky diffs or on request.
---

# Review

Get one independent reviewer, from a different provider than the author, to find real problems in the work, and iterate until no blocker or should-fix remains or the budget runs out. The author coordinates and makes every change; the reviewer only reports.

## 1. Pick the reviewer

1. Honor a reviewer the user named. Otherwise read the ranked list in [reviewers.yaml](reviewers.yaml) (or `~/.config/agent-skills/reviewers.yaml`, which replaces it when present) and take the highest-ranked available model whose harness differs from yours (Claude author → Codex reviewer and vice versa).
2. Prefer a model tagged for the change when one ranks near the top: `security` for auth, payments, secrets or permissions; `ui-ux` for UI; `2d-3d` for graphics; `large-diff` for big changes.
3. Use the model's `default` effort, and its `deep` effort for large or risky changes (several services, payments, auth, data migrations with backfills, concurrency).
4. Check the model is reachable (`codex exec --help`/the models cache, `claude --help`, or `orchestrator_capabilities` in T3 Code). If not, take the next in rank and record the fallback. Never use low, max or ultra effort.

**Council:** run the `council` skill instead of a single reviewer when the user asks for council or thorough review, or when the diff touches security, auth, payments, data loss or concurrency.

## 2. Brief and run

The reviewer sees committed history only. For a PR, review its pushed head. For local work, commit just the change under review first (a WIP commit is fine), leaving unrelated changes uncommitted; an uncommitted change reviews as an empty diff. Prepare a detached checkout of the exact head for the reviewer, outside the author's working tree, and a session directory outside tracked source. Write a brief per [references/brief.md](references/brief.md).

Run each round with `scripts/reviewer.mjs` (usage in [references/cli.md](references/cli.md)). It resumes the same reviewer session every round, so the reviewer keeps context and no extra threads pile up. Run it in the background and wait on the process; never start a second turn while one is running.

## 3. Rounds

**Budget:** 3 rounds; 5 when the change touches security, auth, data loss or concurrency. Round 1 reviews the whole change. Later rounds review the fixes since the last round, and the reviewer states for every earlier finding whether it is **closed**, **partly closed** or **open**; partly closed counts as open.

**Grade every finding yourself** by its impact, whatever the reviewer called it: **blocker** (the intended case is wrong, data loss, security hole), **should** (a real bug callers will hit, a violated documented rule or requirement, a missing regression test for a fixed bug) or **nit** (style, optional extra tests, cases no caller reaches). Fix blockers and shoulds; take a nit only when it is trivial and inside scope.

**Keep the change small:** after each round compare `git diff --shortstat <base>...HEAD` with the size before review. If review grew the change by more than about a quarter without a blocker behind it, cut first.

**Disagreements:** answer with evidence. A nit still disputed after two exchanges is the author's call, recorded with reasoning. A blocker or should still disputed after two exchanges is the user's decision: keep it open and present both positions with a recommendation.

**Ledger:** keep one entry per finding outside tracked source: ID (R1, R2, … stable across rounds), grade, location, disposition (fixed in `<sha>`, rejected with reason, author decision, open), and the round that verified it.

## 4. Finish

- **Converged:** no open or disputed blocker or should, and the reviewer completed its functional and convention checks (anything it could not check is listed as unverified, not passed). Report it as reviewed.
- **Budget spent, only nits open:** the author decides each, and the report lists them as "not approved by the reviewer".
- **Budget spent with a should open:** fix it, then run one **verification pass**: the reviewer checks the whole delta since the last reviewed SHA and the published title, body and attachments, confirms the listed findings are closed, and reports only problems in that delta. A verification pass is not a round. Anything it leaves open is the user's decision.
- **Budget spent with a blocker open:** that is a decision for the user; report the blocker with both sides and a recommendation.

Once the budget is spent, every later change (a CI fix, a sync, babysit's final check) gets a verification pass the same way. Running out of budget is never approval. Report the reviewer model and effort, rounds used, findings fixed, and every author decision. When the review is part of a PR, put that summary in the PR description.
