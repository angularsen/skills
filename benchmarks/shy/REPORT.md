# Shy benchmark: first pass

**Verdict: archive.** On the complex and horrendous tiers, `shy` did not improve correctness (−4 points) and only slightly improved nothing-lost (+4 points), while it made the median run 32% slower. That meets neither branch of the keep rule (≥ 15 points better on both without being slower, or ≥ 30% faster at equal accuracy), pooled or for either model alone.

Run on 2026-12-15: 12 cases × (no skill, shy) × (Claude Opus 5.5 high, Codex gpt-6.3-astra high) × 2 repeats = 96 runs, 0 harness failures, 0 timeouts. The shy arm ran shy's analysis script in 48 of 48 runs. Aggregates are in [results/first-pass.json](results/first-pass.json); how runs are scored is in [README.md](README.md).

## Keep rule (complex + horrendous tiers)

| Scope | Arm | Runs | Correct % | Nothing lost % | Closeness | Median time (s) | Mean input tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| both models | none | 24 | 70.8 | 91.7 | 8.1 | 55.0 | 1.31 M |
| both models | shy | 24 | 66.7 | 95.8 | 7.8 | 72.5 (+32%) | 2.00 M |
| Opus 5.5 | none | 12 | 66.7 | 83.3 | 8.0 | | |
| Opus 5.5 | shy | 12 | 66.7 | 91.7 | 8.0 | +46% | |
| gpt-6.3-astra | none | 12 | 75.0 | 100 | 8.3 | | |
| gpt-6.3-astra | shy | 12 | 66.7 | 100 | 7.6 | +47% | |

## Per tier (both models pooled)

| Tier | Arm | Runs | Correct % | Nothing lost % | Closeness | Median time (s) |
|---|---|---:|---:|---:|---:|---:|
| simple | none | 12 | 100 | 100 | 9.3 | 29.4 |
| simple | shy | 12 | 100 | 100 | 9.3 | 38.8 |
| moderate | none | 12 | 100 | 100 | 9.5 | 40.8 |
| moderate | shy | 12 | 100 | 100 | 9.8 | 46.0 |
| complex | none | 12 | 75.0 | 91.7 | 8.5 | 47.8 |
| complex | shy | 12 | 66.7 | 91.7 | 7.9 | 69.0 |
| horrendous | none | 12 | 66.7 | 91.7 | 7.8 | 55.5 |
| horrendous | shy | 12 | 66.7 | 100 | 7.7 | 75.9 |

## Per arm, model and tier

| Model | Tier | Arm | Correct % | Nothing lost % | Closeness | Median time (s) |
|---|---|---|---:|---:|---:|---:|
| Opus 5.5 | simple | none / shy | 100 / 100 | 100 / 100 | 9.8 / 9.8 | 17.7 / 22.2 |
| Opus 5.5 | moderate | none / shy | 100 / 100 | 100 / 100 | 9.3 / 9.8 | 22.5 / 36.0 |
| Opus 5.5 | complex | none / shy | 66.7 / 66.7 | 83.3 / 83.3 | 8.3 / 8.3 | 24.3 / 37.5 |
| Opus 5.5 | horrendous | none / shy | 66.7 / 66.7 | 83.3 / 100 | 7.7 / 7.7 | 25.0 / 34.6 |
| gpt-6.3-astra | simple | none / shy | 100 / 100 | 100 / 100 | 8.8 / 8.8 | 46.7 / 55.6 |
| gpt-6.3-astra | moderate | none / shy | 100 / 100 | 100 / 100 | 9.7 / 9.8 | 66.6 / 79.8 |
| gpt-6.3-astra | complex | none / shy | 83.3 / 66.7 | 100 / 100 | 8.7 / 7.5 | 55.5 / 78.8 |
| gpt-6.3-astra | horrendous | none / shy | 66.7 / 66.7 | 100 / 100 | 7.8 / 7.7 | 69.1 / 83.2 |

## What the numbers say

- **Every synthetic case was solved by every run, with or without shy**, including the reordered rebase (shy's documented strength), EF migration snapshots, the submodule bump that needs a later upstream merge, and the rename-vs-edit modify/delete. Both models handle these patterns unaided, so shy cannot add accuracy there; it only adds time (+20–60% per case) and input tokens.
- **All misses are on the two hard real merges**, in both arms alike. Agents completed the merge without markers and kept the checklist intents (nothing lost 92–100%), but went beyond the landed merge: extra logging, keeping a draft check the landed merge dropped, moving DTO namespaces. Closeness to the landed merge was 3–7, below the 7 needed to count as correct. Shy did not change this: the hard real horrendous case was 0/8 in both arms, and on the real complex case shy scored lower closeness (Astra 3.5 vs 7) and took longer (median 950–1,020 s vs 610–720 s).
- **Cost**: shy used 19% (Opus) to 74% (Astra) more input tokens per run. Opus spend was $10.64 without shy and $12.47 with it; Codex reports tokens only.

## Model differences

No clear accuracy difference per tier: the two models tie on every tier except complex without shy (Astra 83% vs Opus 67%, one run on one real case), which is within noise at two repeats. Opus is consistently 2–3× faster (median 23 s vs 56 s overall, every tier). That is a speed difference, not a conflict-resolution quality difference, so it does not justify a `conflicts` tag in `reviewers.yaml`.

## Caveats

- The synthetic cases hit the ceiling for both models, so this pass mostly compares speed there; the accuracy comparison rests on 3 real cases. Harder synthetic cases (larger files, many interleaved conflicts, semantic conflicts with no textual overlap) would make a second pass more discriminating.
- Real-case correctness is "closeness ≥ 7 to the merge that actually landed", judged by one model. A resolution can be valid yet different from what was landed, so real-case correctness is conservative for both arms equally.
- Two repeats per cell; differences under ~15 points are noise.
- One judge model (Claude Sonnet 5.5), blind to arm and model but from the same family as one contestant.
- Claude ran with installed skills disabled and Codex with an empty `HOME`, so a globally installed `shy` could not leak into the no-skill arm; Codex's bundled and plugin skills stayed available in both arms.

## Recommendation

Archive `shy` per the keep rule. The plan's second pass (more models, shy without plan files) was conditional on a close result or clear model differences; neither happened, so it is not needed to decide. If conflict handling is revisited, start by adding harder cases with `bench.py`, not by tuning the skill.
