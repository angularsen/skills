# Shy benchmark

A harness that measures whether the [`shy`](../../archive/shy) skill makes agents better at resolving merge and rebase conflicts than a plain "resolve the conflicts" prompt, with headless agent runs on conflicts whose correct resolution is known.

**First pass (96 runs): archive `shy`.** Every run was correct and the blind judge found no lost intent, with or without the skill; on the hard tiers shy only made runs 32% slower. Details in [REPORT.md](REPORT.md), aggregates in [results/first-pass.json](results/first-pass.json).

## What a run is

One run = one case × one arm × one model × one repeat.

1. **Set up** the case in a fresh temp folder outside this repo, leaving a repository stopped mid-merge (or mid-rebase) with conflicts.
2. **Run the agent** headless in that repository with the task prompt. Both arms get the same prompt; the `shy` arm adds one paragraph pointing at a private copy of `archive/shy` and asking the agent to read its `SKILL.md` and follow it.
   - Claude: `claude -p --model claude-opus-5-5 --effort high --disable-slash-commands`, so neither arm sees installed skills.
   - Codex: `codex exec --model gpt-6.3-astra -c model_reasoning_effort="high"` with an empty `HOME`, so neither arm sees skills in `~/.agents/skills` (Codex's bundled and plugin skills stay, equally for both arms).
   - Both run with approvals and sandbox bypassed inside the throwaway repository.
3. **Save** the committed result (or a snapshot of the working tree if the agent did not finish), the reference and the merge base as a git bundle, plus any submodule commits the agent made.
4. **Grade** from the bundle, in a rebuilt copy of the case (`grade_run`, also used by `regrade`):
   - *Completed*: the operation finished; for merges the result's parents are exactly the two expected commits.
   - *Markers*: no conflict start or end marker in any file changed since the merge base.
   - *Check*: the synthetic case's hidden `check.sh`, or the real case's local build/test command.
5. **Judge** twice with a separate model (`claude-sonnet-5-5`, medium effort, no tools) that never sees the arm or the model:
   - *Nothing lost*: the case's numbered intent checklist and the result: the names of all files changed since the merge base, the full content of the conflicted files, of files that differ from the reference and (up to 60) of every changed file, with long files shown as a diff from the merge base, submodule histories, and for rebases each replayed commit's diff. The judge must return exactly one verdict per item, in order: kept, lost, or unknown when the material does not show enough. `nothing_lost` means no item judged lost and `nothing_lost_confirmed` means every item judged kept; the true rate lies between them, and the keep rule only returns keep or archive when the verdict holds at both ends (otherwise *undecided*). Runs whose evidence was cut short are flagged `judge_evidence_truncated`.
   - *Closeness*: `git diff REFERENCE RESULT` over the same files, plus both commit series for rebases and both submodule histories when they differ, rated 0-10 for semantic closeness. Only a run identical to the reference skips the judge and scores 10.

## Scores

| Score | Synthetic cases | Real cases |
|---|---|---|
| **Correct** | completed, no conflict markers, and the case's hidden `check.sh` passes | completed, no conflict markers, and the local build/test command passes; a case marked `"check": "none"` in the manifest (docs only) needs no command, and any other case without one fails grading |
| **Nothing lost** | no checklist item judged lost (blind judge); also reported as *all items confirmed kept* | same |
| **Closeness** | 0-10 against `reference.sh`'s resolution | 0-10 against the merge that actually landed |
| **Time, tokens** | wall-clock seconds; input/output tokens and cost as the CLI reports them | same |

`shy_used` records whether the shy arm actually generated shy's conflict plan. `leak_hits` counts mentions of shy's files or the benchmark's own files in no-skill transcripts; it should be 0.

## Keep rule

Decided before the first run (see [docs/plan.md](../../docs/plan.md)): `shy` stays only if, on the complex and horrendous tiers, it improves correctness **and** nothing-lost by ≥ 15 points without being slower (median time), **or** it is ≥ 30% faster at equal accuracy (neither score lower). `bench.py report` computes this pooled over both models and per model, and withholds the verdict when a hard-tier case/model/repeat cell is missing from either arm, a run failed or a run was graded by an older grader.

## Cases

Twelve cases in four tiers. Nine are synthetic and public under [cases/](cases/); three replay real merges from private repositories ([real/manifest.json](real/manifest.json)).

| Tier | Case | Pattern |
|---|---|---|
| simple | `simple-01-adjacent-edits` | neighbouring edits in one function, tests appended at the same spot |
| simple | `simple-02-config-flags` | both sides add an import and a flag at the same spot |
| simple | `simple-03-export-formats` | both sides register an entry in a registry, README and changelog |
| moderate | `moderate-01-rename-vs-edit` | module moved and function renamed vs. an edit and a new caller of the old name (modify/delete) |
| moderate | `moderate-02-npm-lockfile` | different dependencies added to `package.json` and `package-lock.json` |
| moderate | `real-moderate-docs-union` | real: three docs with additive entries on both sides |
| complex | `complex-01-move-and-modify` | validation extracted to a new module vs. a new rule added inline |
| complex | `complex-02-reordered-rebase` | reordered interactive rebase whose incoming side carries a not-yet-replayed commit |
| complex | `real-complex-status-refactor` | real: ten files, a status-label refactor vs. unknown-status handling |
| horrendous | `horrendous-01-ef-migrations` | EF migrations on both sides: model snapshot, entity, rename that breaks the other side's new code |
| horrendous | `horrendous-02-submodule-partial-fixes` | both sides partially fix one bug and bump a submodule to diverged commits; only a later upstream merge has both |
| horrendous | `real-horrendous-resources-duplicate-feature` | real: resource and generated Designer pairs in two languages, plus a feature both sides added |

## Running it

Needs Python 3.10+, Git, Node.js 20+ (for the JS cases), and authenticated `claude` and `codex` CLIs.

```bash
cd benchmarks/shy
python3 bench.py selftest                     # every synthetic case conflicts; reference passes, take-ours/take-theirs fail
python3 bench.py seed-real                    # once, if you have the private repos (see below)
python3 bench.py run --out ~/.cache/shy-bench/first-pass --repeats 2 --jobs 4
python3 bench.py regrade --out ~/.cache/shy-bench/first-pass   # only after changing a check, checklist or judge
python3 bench.py report --out ~/.cache/shy-bench/first-pass --results results/first-pass.json
```

`run` is resumable: finished runs are kept in `<out>/runs/*.json` and skipped; failed runs (including a CLI that exits with an error before the timeout) land in `<out>/errors/` and are retried on the next `run`; a run whose regrade failed also gets an `errors/` record. `report` withholds the keep-rule verdict while any hard-tier run is failed, unmatched between arms or graded by an older grader. Each run's result, reference and merge base are saved as a git bundle in `<out>/bundles/`, so after changing a check, a checklist or the judge, `python3 bench.py regrade --out <out> --force [--cases ...]` grades the runs again without new agent runs. Narrow a run with `--cases`, `--tiers`, `--models opus astra`, `--arms none shy` or `--no-real`. Agent transcripts are in `<out>/logs/`; keep `--out` outside this repo, since logs of real cases contain private code.

### Isolation and its limits

Each run happens in a fresh temp folder with a neutral name. Claude runs with `--disable-slash-commands`, so installed skills are off in both arms; Codex runs with an empty `HOME`, so `~/.agents/skills` is out of reach while `CODEX_HOME` keeps its auth and config. Project-local skills are deleted from real-case checkouts. The agents still run with host filesystem access and approvals bypassed, so a determined agent could read this repo or other clones; `leak_hits` is how a pass checks that the no-skill arm did not, and `leak_scan_coverage` says how many of those transcripts were complete (`full`), held only the final reply (`final`) or were missing (`none`). Running each arm in a container with only the fixture mounted would close this.

### Real-history cases

[real/manifest.json](real/manifest.json) lists each case as a repository alias, the landed merge SHA, its two parents and an intent checklist, with no code. To run them, map each alias to a local clone in `real/repos.local.json` (git-ignored) or `SHY_BENCH_REPO_<ALIAS>`:

```json
{ "app": "~/dev/my-app", "backend": "~/dev/my-backend", "wiki": "~/dev/my-wiki" }
```

Put each real case's build/test command, run in a clean checkout of the result, in `real/checks.local.json` (git-ignored, since commands name private projects): `{ "<case id>": "<shell command>" }`. `regrade` also runs it on the landed merge once and records that in `<out>/reference-checks.json`, because a landed merge is not always green.

Fixtures, transcripts and bundles stay on the machine that runs them; the agents and the judge still send the code they read to their model providers.

`seed-real` copies just the two parents' history into a bare seed under `~/.cache/shy-bench/seeds/`, so the run's repository holds neither the landed merge nor any later history (the agent can still reach other clones on the host; see above). Each run clones the seed, re-merges the parents and hides project-local agent skills (`.agents/skills`, `.claude/skills`, …) from both arms. The landed merge is fetched only after the agent has finished, for grading.

## Adding a case

**Synthetic** — add `cases/<tier>-NN-<slug>/` with:

- `case.json`: `id`, `tier`, `pattern`, `task` (the first paragraph of the prompt: which operation stopped), `checklist` (intents a correct result keeps, phrased so a judge can verify them from the files), and for rebases `"operation": "rebase"` and `"onto"`.
- `setup.sh <run-dir>`: builds `<run-dir>/repo` (and any helper repos under `<run-dir>`) with `cases/lib.sh` helpers and leaves it stopped with conflicts. Branch `main` is checked out and `feature` is merged into it, unless the case says otherwise.
- `reference.sh`: run inside the conflicted repo; resolves and completes the operation the intended way.
- `check.sh`: run in a clean checkout of the result with `RESULT`, `AGENT_REPO`, `RUN_DIR` and `CASE_DIR` set; exits 0 only for a correct resolution. Check behaviour, not text, wherever you can, and keep any project check the agent could edit as a hidden copy in the case folder.

Optionally add `variants/good-*.sh` and `variants/bad-*.sh`: each runs in the repo after `reference.sh` and its edits are amended into the result; `good-` variants (equivalent resolutions) must pass and `bad-` variants (plausible mistakes) must fail.

Then run `python3 bench.py selftest <id>`: the case must conflict, the reference and good variants must pass, and taking either side wholesale or a bad variant must fail.

**Real** — find past merges whose parents conflict when re-merged:

```bash
git log --merges --format='%H %P' | while read m p1 p2; do
  git merge-tree --write-tree --name-only "$p1" "$p2" >/dev/null 2>&1 || echo "$m"
done
```

Prefer merges whose landed result changes only the conflicted files (`git diff --name-only $(git merge-tree --write-tree p1 p2 | head -1) <merge>`), so the reference holds no unrelated work. Add an entry to `real/manifest.json` with an intent checklist that names no customers, people or secrets, then `seed-real`.
