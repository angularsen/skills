# Shy benchmark: first pass

**Verdict: archive.** On the complex and horrendous tiers, both arms were correct in every run (100% with or without `shy`), and the blind judge found no lost checklist item in either arm. `shy` made the median run 32% slower. The keep rule needs ≥ 15 points better correctness *and* nothing-lost without being slower, or ≥ 30% faster at equal accuracy. Equal correctness and a slowdown fail both branches, pooled and for either model alone, whatever the unknown checklist items turn out to be.

Run on 2026-12-15: 12 cases × (no skill, shy) × (Claude Opus 5.5 high, Codex gpt-6.3-astra high) × 2 repeats = 96 runs. There were 0 harness failures and 0 timeouts, every case/model/repeat cell is present in both arms, and every run is graded by the current grader. The shy arm ran shy's analysis script in 48 of 48 runs. Aggregates are in [results/first-pass.json](results/first-pass.json); how runs are scored is in [README.md](README.md).

## Keep rule (complex + horrendous tiers)

"No item lost" counts runs where the blind judge marked no checklist item as lost. "All items confirmed" also requires every item judged kept, so unknown items (ones the judge could not decide from the evidence it was shown) count against it. The true nothing-lost rate lies between the two.

| Scope | Arm | Runs | Correct % | No item lost % | All items confirmed % | Unknown items | Closeness | Median time (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| both models | none | 24 | 100 | 100 | 58.3 | 11 | 7.7 | 55.0 |
| both models | shy | 24 | 100 | 100 | 79.2 | 5 | 7.5 | 72.5 (+32%) |
| Opus 5.5 | none | 12 | 100 | 100 | 58.3 | 6 | 7.8 | 24.4 |
| Opus 5.5 | shy | 12 | 100 | 100 | 83.3 | 2 | 7.8 | 35.6 (+46%) |
| gpt-6.3-astra | none | 12 | 100 | 100 | 58.3 | 5 | 7.7 | 56.1 |
| gpt-6.3-astra | shy | 12 | 100 | 100 | 75 | 3 | 7.3 | 82.2 (+47%) |

## Per tier (both models pooled)

| Tier | Arm | Runs | Correct % | No item lost % | All items confirmed % | Unknown items | Closeness | Median time (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| simple | none | 12 | 100 | 100 | 91.7 | 1 | 9.2 | 29.4 |
| simple | shy | 12 | 100 | 100 | 91.7 | 1 | 9.2 | 38.8 |
| moderate | none | 12 | 100 | 100 | 91.7 | 1 | 9.5 | 40.8 |
| moderate | shy | 12 | 100 | 100 | 100 | 0 | 9.8 | 46.0 |
| complex | none | 12 | 100 | 100 | 41.7 | 7 | 7.8 | 47.8 |
| complex | shy | 12 | 100 | 100 | 75 | 3 | 7.5 | 69.0 |
| horrendous | none | 12 | 100 | 100 | 75 | 4 | 7.7 | 55.5 |
| horrendous | shy | 12 | 100 | 100 | 83.3 | 2 | 7.6 | 75.9 |

## Per arm, model and tier

| Model | Tier | Correct % none / shy | No item lost % none / shy | All items confirmed % none / shy | Unknown items none / shy | Closeness none / shy | Median time (s) none / shy |
|---|---|---:|---:|---:|---:|---:|---:|
| Opus 5.5 | simple | 100 / 100 | 100 / 100 | 100 / 83.3 | 0 / 1 | 9.8 / 9.8 | 17.7 / 22.2 |
| Opus 5.5 | moderate | 100 / 100 | 100 / 100 | 83.3 / 100 | 1 / 0 | 9.3 / 9.7 | 22.5 / 36.0 |
| Opus 5.5 | complex | 100 / 100 | 100 / 100 | 33.3 / 66.7 | 4 / 2 | 7.8 / 8 | 24.3 / 37.5 |
| Opus 5.5 | horrendous | 100 / 100 | 100 / 100 | 83.3 / 100 | 2 / 0 | 7.7 / 7.5 | 25.0 / 34.6 |
| gpt-6.3-astra | simple | 100 / 100 | 100 / 100 | 83.3 / 100 | 1 / 0 | 8.5 / 8.5 | 46.7 / 55.6 |
| gpt-6.3-astra | moderate | 100 / 100 | 100 / 100 | 100 / 100 | 0 / 0 | 9.7 / 9.8 | 66.6 / 79.8 |
| gpt-6.3-astra | complex | 100 / 100 | 100 / 100 | 50 / 83.3 | 3 / 1 | 7.7 / 7 | 55.5 / 78.8 |
| gpt-6.3-astra | horrendous | 100 / 100 | 100 / 100 | 66.7 / 66.7 | 2 / 2 | 7.7 / 7.7 | 69.1 / 83.2 |

## What the numbers say

- **Every run produced a correct resolution, and the judge found nothing lost, with or without shy.** All nine synthetic cases passed their hidden checks in all 72 runs. That includes the reordered rebase (shy's documented strength), the EF migration snapshots, the submodule bump that needs a later upstream merge, and the rename-vs-edit modify/delete. All 24 real-case runs completed without markers and passed the project's own build; the complex case also passed its typecheck and tests. Both models handle these patterns unaided, so shy had no accuracy to add.
- **Unknown checklist items are about evidence, not resolutions.** Most are on the two hard real merges, whose evidence is cut short because they touch many files. Typically the judge cannot see a file that an import or resource key depends on; the build that passed in every run checks those. Shy runs had fewer unknowns on the hard tiers (5 items in 5 runs vs 11 items in 10 runs), so its confirmed rate is 21 points higher (79% vs 58%). That may mean shy keeps changes easier to verify, or it may be judge variance at two repeats. It cannot change the verdict, because correctness is equal and shy is slower.
- **Closeness to the landed merge is low on the hard real cases in both arms** (3–6 out of 10), because agents fixed more than the landed merge did. The horrendous case's landed merge does not build in this environment, while every agent result does.
- **Shy costs time and tokens everywhere.** Median runs were 13–44% longer per tier, and input tokens per run rose 19% (Opus) to 74% (Astra). Opus spend was $10.64 without shy and $12.47 with it; Codex reports tokens only.

## Model differences

There is no accuracy difference: both models were correct in every run with no item judged lost, and their confirmed rates are within a run or two of each other per tier. Opus is consistently 2–3× faster (median 22.5 s vs 55.6 s overall without shy, and faster on every tier). That is a speed difference, not a difference in conflict-resolution quality, so it does not justify a `conflicts` tag in `reviewers.yaml`.

## Caveats

- The cases hit the ceiling for both models, so this pass compares mostly speed. Harder cases would make a second pass more discriminating: larger files, many interleaved conflicts, and semantic conflicts with no textual overlap.
- Real-case build checks run locally against private projects. The backend build pins C# 12, because both parents fail to compile under the only installed SDK's default language version. The docs case has no build, so it counts as correct when completed without markers.
- Two repeats per cell; differences under ~15 points are noise.
- One judge model (Claude Sonnet 5.5), blind to arm and model but from the same family as one contestant.
- Agents ran with host filesystem access. Installed skills were off (Claude) or out of reach (Codex, empty `HOME`) in both arms, and project-local skills were deleted. The leak scan covered all 24 no-skill Codex transcripts in full and found no access to shy or benchmark files. The 24 no-skill Claude logs of this pass hold only the final reply, so access by Claude is not ruled out; later passes keep the full stream. Even if a leak happened, it could only have helped the no-skill arm match shy, and both arms already scored 100%.

## Recommendation

Archive `shy` per the keep rule. The plan's second pass (more models, shy without plan files) was conditional on a close result or clear model differences. Neither happened, so it is not needed to decide. If conflict handling is revisited, start by adding harder cases with `bench.py`, not by tuning the skill.
