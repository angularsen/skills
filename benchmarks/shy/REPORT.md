# Shy benchmark: first pass

**Verdict: archive.** On the complex and horrendous tiers, every run was correct with or without `shy` (100% in both arms). `shy` raised nothing-lost by 8 points (83% → 92%), below the 15 the keep rule asks for, and made the median run 32% slower, so neither branch of the rule is met, pooled or for either model alone.

Run on 2026-12-15: 12 cases × (no skill, shy) × (Claude Opus 5.5 high, Codex gpt-6.3-astra high) × 2 repeats = 96 runs, 0 harness failures, 0 timeouts, every case/model/repeat cell present in both arms. The shy arm ran shy's analysis script in 48 of 48 runs; no no-skill transcript mentions shy's files or the benchmark's own files. Aggregates are in [results/first-pass.json](results/first-pass.json); how runs are scored is in [README.md](README.md).

## Keep rule (complex + horrendous tiers)

| Scope | Arm | Runs | Correct % | Nothing lost % | Closeness | Median time (s) | Mean input tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| both models | none | 24 | 100 | 83.3 | 7.7 | 55.0 | 1.31 M |
| both models | shy | 24 | 100 | 91.7 | 7.5 | 72.5 (+32%) | 2.00 M |
| Opus 5.5 | none | 12 | 100 | 83.3 | 7.7 | | |
| Opus 5.5 | shy | 12 | 100 | 91.7 | 7.6 | +46% | |
| gpt-6.3-astra | none | 12 | 100 | 83.3 | 7.7 | | |
| gpt-6.3-astra | shy | 12 | 100 | 91.7 | 7.3 | +47% | |

## Per tier (both models pooled)

| Tier | Arm | Runs | Correct % | Nothing lost % | Closeness | Median time (s) |
|---|---|---:|---:|---:|---:|---:|
| simple | none | 12 | 100 | 100 | 9.2 | 29.4 |
| simple | shy | 12 | 100 | 100 | 9.3 | 38.8 |
| moderate | none | 12 | 100 | 100 | 9.4 | 40.8 |
| moderate | shy | 12 | 100 | 100 | 9.8 | 46.0 |
| complex | none | 12 | 100 | 75.0 | 7.7 | 47.8 |
| complex | shy | 12 | 100 | 83.3 | 7.3 | 69.0 |
| horrendous | none | 12 | 100 | 91.7 | 7.7 | 55.5 |
| horrendous | shy | 12 | 100 | 100 | 7.7 | 75.9 |

## Per arm, model and tier

| Model | Tier | Correct % none / shy | Nothing lost % none / shy | Closeness none / shy | Median time (s) none / shy |
|---|---|---:|---:|---:|---:|
| Opus 5.5 | simple | 100 / 100 | 100 / 100 | 9.8 / 9.8 | 17.7 / 22.2 |
| Opus 5.5 | moderate | 100 / 100 | 100 / 100 | 9.2 / 9.7 | 22.5 / 36.0 |
| Opus 5.5 | complex | 100 / 100 | 83.3 / 83.3 | 7.7 / 7.5 | 24.3 / 37.5 |
| Opus 5.5 | horrendous | 100 / 100 | 83.3 / 100 | 7.7 / 7.7 | 25.0 / 34.6 |
| gpt-6.3-astra | simple | 100 / 100 | 100 / 100 | 8.5 / 8.7 | 46.7 / 55.6 |
| gpt-6.3-astra | moderate | 100 / 100 | 100 / 100 | 9.7 / 9.8 | 66.6 / 79.8 |
| gpt-6.3-astra | complex | 100 / 100 | 66.7 / 83.3 | 7.7 / 7.0 | 55.5 / 78.8 |
| gpt-6.3-astra | horrendous | 100 / 100 | 100 / 100 | 7.7 / 7.7 | 69.1 / 83.2 |

## What the numbers say

- **Every run produced a correct resolution, with or without shy.** All nine synthetic cases passed their hidden checks in all 72 runs, including the reordered rebase (shy's documented strength), EF migration snapshots, the submodule bump that needs a later upstream merge, and the rename-vs-edit modify/delete. All 24 real-case runs completed without markers and passed the project's own build (and, for the complex case, typecheck and tests). Both models handle these patterns unaided, so shy had no accuracy to add.
- **Nothing-lost misses are all on the two hard real merges: 4 of 8 runs without shy, 2 of 8 with it.** Three of the four misses without shy and both with shy are on the complex real case, where the judge could not confirm from the evidence it was shown (cut short, since these merges touch many files) that imports stayed consistent; the typecheck that passed in every run checks exactly that. The other miss (horrendous, without shy) has the same cause. A gap of two runs at two repeats is noise, not a 15-point effect.
- **Closeness to the landed merge is low on the hard real cases in both arms** (3–6 out of 10): agents fixed more than the landed merge did. The horrendous case's landed merge does not build in this environment, while every agent result does, so a low score there is not a miss.
- **Shy costs time and tokens everywhere**: median runs 13–44% longer per tier, 19% (Opus) to 74% (Astra) more input tokens per run. Opus spend was $10.64 without shy and $12.47 with it; Codex reports tokens only.

## Model differences

No accuracy difference: both models were correct in every run, and their nothing-lost differs by at most one run per tier. Opus is consistently 2–3× faster (median 22.5 s vs 55.6 s overall without shy, faster on every tier). That is a speed difference, not a conflict-resolution quality difference, so it does not justify a `conflicts` tag in `reviewers.yaml`.

## Caveats

- The cases hit the ceiling for both models, so this pass mostly compares nothing-lost and speed. Harder cases (larger files, many interleaved conflicts, semantic conflicts with no textual overlap) would make a second pass more discriminating.
- Real-case build checks run locally against private projects; the docs case has no build, so it counts as correct when completed without markers. Real-case judge evidence is cut to 150 KB, which caused most nothing-lost misses.
- Two repeats per cell; differences under ~15 points are noise.
- One judge model (Claude Sonnet 5.5), blind to arm and model but from the same family as one contestant.
- Agents ran with host filesystem access. Installed skills were off (Claude) or out of reach (Codex, empty `HOME`) in both arms, and project-local skills were deleted. A scan of no-skill Codex transcripts found no access to shy or benchmark files. Claude transcripts of this pass kept only the final message, so they could not be scanned; later passes keep the full stream.

## Recommendation

Archive `shy` per the keep rule. The plan's second pass (more models, shy without plan files) was conditional on a close result or clear model differences; neither happened, so it is not needed to decide. If conflict handling is revisited, start by adding harder cases with `bench.py`, not by tuning the skill.
