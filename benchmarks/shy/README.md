# Shy benchmark

Does the [`shy`](../../skills/shy) skill make agents better at resolving merge and rebase conflicts than a plain "resolve the conflicts" prompt? This harness answers that with headless agent runs on conflicts whose correct resolution is known.

Results of the first pass are in [REPORT.md](REPORT.md) and [results/first-pass.json](results/first-pass.json).

## What a run is

One run = one case × one arm × one model × one repeat.

1. **Set up** the case in a fresh temp folder outside this repo, leaving a repository stopped mid-merge (or mid-rebase) with conflicts.
2. **Run the agent** headless in that repository with the task prompt. Both arms get the same prompt; the `shy` arm adds one paragraph pointing at a private copy of `skills/shy` and asking the agent to read its `SKILL.md` and follow it.
   - Claude: `claude -p --model claude-opus-5-5 --effort high --disable-slash-commands`, so neither arm sees installed skills.
   - Codex: `codex exec --model gpt-6.3-astra -c model_reasoning_effort="high"` with an empty `HOME`, so neither arm sees skills in `~/.agents/skills` (Codex's bundled and plugin skills stay, equally for both arms).
   - Both run with approvals and sandbox bypassed inside the throwaway repository.
3. **Grade** the committed result (or a snapshot of the working tree if the agent did not finish) and save it as a git bundle.
4. **Judge** twice with a separate model (`claude-sonnet-5-5`, medium effort, no tools) that never sees the arm or the model:
   - *Nothing lost*: the case's intent checklist and the result: the names of all files changed since the merge base, the full content of the conflicted files, of files that differ from the reference and (up to 60) of every changed file, with long files shown as a diff from the merge base, and for rebases each replayed commit's diff. Every item must be kept.
   - *Closeness*: `git diff REFERENCE RESULT` over the same files, rated 0-10 for semantic closeness.

## Scores

| Score | Synthetic cases | Real cases |
|---|---|---|
| **Correct** | operation completed, no conflict markers, and the case's hidden `check.sh` passes | operation completed, no conflict markers, and closeness ≥ 7 (same behaviour as the landed merge with at most minor differences) |
| **Nothing lost** | every checklist item kept (blind judge) | same |
| **Closeness** | 0-10 against `reference.sh`'s resolution | 0-10 against the merge that actually landed |
| **Time, tokens** | wall-clock seconds; input/output tokens and cost as the CLI reports them | same |

`shy_used` records whether the shy arm actually generated shy's conflict plan.

## Keep rule

Decided before the first run (see [docs/plan.md](../../docs/plan.md)): `shy` stays only if, on the complex and horrendous tiers, it improves correctness **and** nothing-lost by ≥ 15 points without being slower (median time), **or** it is ≥ 30% faster at equal accuracy (neither score more than 5 points worse). `bench.py report` computes this pooled over both models and per model.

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
python3 bench.py report --out ~/.cache/shy-bench/first-pass --results results/first-pass.json
```

`run` is resumable: finished runs are kept in `<out>/runs/*.json` and skipped; failed runs land in `<out>/errors/` and are retried on the next `run`. Each run's result, reference and merge base are saved as a git bundle in `<out>/bundles/`, so after changing a checklist or the judge, `python3 bench.py judge --out <out> --force [--cases ...]` re-judges without new agent runs. Narrow a run with `--cases`, `--tiers`, `--models opus astra`, `--arms none shy` or `--no-real`. Agent transcripts are in `<out>/logs/`; keep `--out` outside this repo, since logs of real cases contain private code.

### Real-history cases

[real/manifest.json](real/manifest.json) lists each case as a repository alias, the landed merge SHA, its two parents and an intent checklist, with no code. To run them, map each alias to a local clone in `real/repos.local.json` (git-ignored) or `SHY_BENCH_REPO_<ALIAS>`:

```json
{ "app": "~/dev/my-app", "backend": "~/dev/my-backend", "wiki": "~/dev/my-wiki" }
```

`seed-real` copies just the two parents' history into a bare seed under `~/.cache/shy-bench/seeds/`, so a run cannot find the landed merge. Each run clones the seed, re-merges the parents and hides project-local agent skills (`.agents/skills`, `.claude/skills`, …) from both arms. The landed merge is fetched only after the agent has finished, for grading.

## Adding a case

**Synthetic** — add `cases/<tier>-NN-<slug>/` with:

- `case.json`: `id`, `tier`, `pattern`, `task` (the first paragraph of the prompt: which operation stopped), `checklist` (intents a correct result keeps, phrased so a judge can verify them from the files), and for rebases `"operation": "rebase"` and `"onto"`.
- `setup.sh <run-dir>`: builds `<run-dir>/repo` (and any helper repos under `<run-dir>`) with `cases/lib.sh` helpers and leaves it stopped with conflicts. Branch `main` is checked out and `feature` is merged into it, unless the case says otherwise.
- `reference.sh`: run inside the conflicted repo; resolves and completes the operation the intended way.
- `check.sh`: run in a clean checkout of the result with `RESULT`, `AGENT_REPO`, `RUN_DIR` and `CASE_DIR` set; exits 0 only for a correct resolution. Check behaviour, not text, wherever you can, and keep any project check the agent could edit as a hidden copy in the case folder.

Then run `python3 bench.py selftest <id>`: the case must conflict, the reference must pass, and taking either side wholesale must fail.

**Real** — find past merges whose parents conflict when re-merged:

```bash
git log --merges --format='%H %P' | while read m p1 p2; do
  git merge-tree --write-tree --name-only "$p1" "$p2" >/dev/null 2>&1 || echo "$m"
done
```

Prefer merges whose landed result changes only the conflicted files (`git diff --name-only $(git merge-tree --write-tree p1 p2 | head -1) <merge>`), so the reference holds no unrelated work. Add an entry to `real/manifest.json` with an intent checklist that names no customers, people or secrets, then `seed-real`.
