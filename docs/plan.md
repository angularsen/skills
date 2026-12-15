# Skills plan (December 2026)

Decisions from a planning session that compared these skills with [tstack](https://github.com/t3dotgg/tstack/tree/b4260d887cf22bd26617cdf86847138577d46414/skills), the mattpocock-skills plugin and the skills in my work repos, against how I actually work with agents. Delegated tasks and later sessions read this file instead of that thread. Check items off as they land.

## Evidence

From about 1,940 of my messages to agents (mid-November to 9 December 2026), T3 Code threads and about 50 PRs. Counts are approximate.

| What I kept doing | Count | Answer |
|---|---|---|
| "ship and babysit PR, link me PR + preview when ready" | ~60 | `ship` |
| merge go-ahead ("just merge") vs "don't merge" | ~63 vs ~11 | full send by default, full stop opt-in |
| "settle thread", "we done here?", "what's next?" | ~50 | `wrap-up` |
| "retry 1pw", "resume" after errors or compaction | ~60 | global instructions |
| "report back in the Slack thread" | 21 | `ship` step, `slack-voice` |
| "shorter", "too much detail" | 27 | global instructions, `pr` rules |
| asking for screenshots of UI changes | frequent | visual proof in every PR flow |

- `babysit-pr` was the workhorse (~50 invocations) but some PRs took 9–17 review rounds, often because a fix landed only in part; each round became its own thread, and waiting meant polling.
- 31 of 37 review delegations went to Codex Sol: one cross-provider reviewer is already the default.
- Zero invocations: `squash-branch`, `retro`, tdd, diagnose.
- Work repos already share conventions through the company wiki (consumed as a submodule) with thin wrapper skills per repo.

## Principles

1. **Evidence first.** A skill is added only for an observed repeated instruction, correction or stall, cited in its PR. Usage is measured every two weeks; unused skills are archived to `archive/` (kept, uninstalled), and deleted only by explicit decision.
2. **Three tiers.** Personal skills in this repo, installed globally for Claude Code and Codex. Team conventions in the company wiki, reached through each repo's wiki submodule and thin wrappers. Repo-specific skills in the repo's `.agents/skills/`, with `.claude/skills` symlinked to it.
3. **Adapt, credit, or keep.** Outside skills are copied and adapted with the upstream commit recorded where they need changes, and installed as-is where they don't (mattpocock-skills stays a plugin).
4. **Portable.** Skills work in Claude Code and Codex, use T3 Code tools when present and fall back to CLIs otherwise. Gemini is an optional reviewer once installed; nothing depends on it.
5. **Repo conventions win.** Commit and PR attribution follows the repo; where a repo has none, the `Agent-*` footer from `agent-footer` replaces `Co-Authored-By`.
6. **Never archive sessions.** Wrap-up settles T3 Code threads (easy to reopen) and does nothing archival in any harness.

## Skills and changes

### Review
- `review`: one reviewer from another provider, chosen from `reviewers.yaml`. Round budget 3 (5 when security, auth, data loss or concurrency is touched); the budget running out escalates, it is not approval. Author re-grades findings as blocker / should / nit. Reviewer confirms earlier findings are fully closed. One reviewer session resumed across rounds. "Review grew the diff, cut first." Brings in `council` on request or for high-risk diffs. Works before a PR exists.
- `council`: N reviewers picked by strength tags, triaged as each arrives, merged into the same ledger.
- `reviewers.yaml`: hand-edited, per model provider, harness, rank, tags (`security`, `reasoning`, `ui-ux`, `2d-3d`, `fast`, later `conflicts`), availability, with dated sources. Researched against current benchmarks and sentiment, including recent launches such as Astra 6.3. Override per machine under `~/.config`. Refreshed by an agent proposing a reviewed diff.
- `babysit-pr`: keeps PR mechanics (CI, bots, conflicts, merge) and calls `review`. Waits on events (`watch_pull_request`, or a `pr-wait` style watcher) instead of polling.

### Shipping
- `ship`: commit → PR (repo's own skills) → babysit → merge → optional Slack report-back → `wrap-up`. Full send by default: it merges unless a human decision is needed. Full stop (never merge, disable auto-merge, hand back) is opt-in. Human review with preview links or QR codes is opt-in. Ends at merge; deploying is the repo's own skill and runs only on request.
- Stops for a human only for: irreversible or production-affecting steps beyond the merge (data migrations, destructive SQL, spending money); a product or UX choice nothing specifies; a reviewer disagreement open after two exchanges; the review budget exhausted with blockers; changing CI, branch protection or security settings; anything sent outside the team. Other decisions are made and recorded in the PR description.
- Visual proof: any UI/UX change gets before/after screenshots side by side (video when motion or long flows matter), uploaded with `gh pr create|edit|comment --attach` (gh 2.99+); an orphan `pr-assets` branch only where `--attach` is unavailable. Repo guidelines set the viewport (for example modern mobile first for a consumer app, desktop for an admin UI, both when unclear or when both layouts change). The agent checks the result against the repo's design guidelines and lists deviations.
- `sync-pr` (adapted from tstack `modernize`): list what changed on the default branch since the last sync, highlighting commits that touch the PR's files or concepts; update the branch the repo's way (merge for squash repos, rebase for linear ones; conflicts by plain resolution, since the benchmark archived `shy`); then judge CONTINUE / REWORK / CLOSE / DECIDE with a 15-second summary. Babysit runs it when a PR is behind or conflicted. `squash-branch` becomes its optional "and squash" step and is archived.
- PR description fallback for repos without a `pr` skill, with tstack `file-pr`'s problem-first, short format, as a reference inside `ship` (a personal skill named `pr` would shadow the repos' own `pr` skills).

### Sessions
- `wrap-up` (replaces `retro`): inventory what the session owns, classify outstanding vs follow-up, recap with recommended next steps and decisions, offer resolve / park / discard all, save anything recoverable for 7 days, clean up, propose learnings, settle.
- Global instructions in `global/AGENTS.md`, written into a managed block of `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md` by `scripts/bootstrap`; machine-specific notes live outside the block.

### Measurement
- `skill-usage`: scans Claude/Codex transcripts (T3 threads run through them), writes counts only (invocations and sessions per skill, counts per named phrase category, never quoted messages) to `~/.agents/metrics/<date>-<machine>.json`, a clone of the private `agent-metrics` repo. The bootstrap's weekly update snapshots every two weeks; the skill compares snapshots across machines and proposes archive, merge, improve or new skills. The numbers above are the baseline, next to a measured snapshot of the same window.

### Shy benchmark
`shy` stays only if it clearly beats plain agent conflict resolution: on the complex and horrendous tiers, ≥15 points better on correctness and nothing-lost without being slower, or ≥30% faster at equal accuracy.
- About 20 cases in four tiers: replayed real merges from work repos (scores only; cases run locally by commit SHA) and public synthetic cases (rename vs edit, parallel refactors, move + modify, lockfiles, migrations, submodule bumps, overlapping partial fixes).
- Scores: build and tests pass; nothing lost (per-case intent checklist, blind judge); closeness to the reference resolution; time and tokens. Headless runs in throwaway worktrees.
- First pass: 12 cases × (no skill, shy) × (Opus 5.5, Astra 6.3) × 2 repeats. A second pass adds models and a shy variant without plan files, only if the first is close or models differ clearly. Clear model differences become a `conflicts` tag in `reviewers.yaml`.

### Work repos (via the wiki)
- Wiki: `setup-agent-skills` script called from each repo's worktree init (submodule present, `.claude/skills` symlink, commit/pr wrappers present); `pr` skill adopts the short problem-first format and visual proof; company rules in the wiki `AGENTS.md` (docs describe current state, load the design skill for UI work, app copy language); a note recommending teammates install `ship`, `review`, `council`, `babysit-pr` and `wrap-up` from this repo.
- Backend monorepo: its `ship` shrinks to a `ship-conventions` reference read by the personal skills; remove its copies of `shy` (after merging anything better into this repo's version, subject to the benchmark) and the grill skills; drop stale permissions.
- Admin: add the `.claude/skills` symlink and commit/pr wrappers. App: the init hook.

## Rollout

| PR | Repo | Contents | Status |
|---|---|---|---|
| A | skills | `wrap-up`, `agent-footer`, global instructions + bootstrap, archive (`retro`), candidates, this plan | merged (#7) |
| B | skills | `review`, `council`, `reviewers.yaml`, babysit split and hardening, `sync-pr`, `ship`, `pr` fallback, visual proof; archive `squash-branch` | merged (#8) |
| C | skills | `skill-usage`, private metrics repo, baseline, two-week schedule | merged (#9) |
| D | wiki | setup script, `pr` rules, company rules, teammate install note | pushed to wiki main |
| F | skills | `shy` benchmark | merged (#10): archive `shy` |
| E | work repos | monorepo cleanup and `ship-conventions`, admin and app setup | core, admin, app merged; core `shy` removal in review |

`agent-cleanup` stays until the first usage snapshot decides whether it is archived or folded into `disk-cleanup`.
