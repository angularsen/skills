# Archived skills

Skills that are no longer installed. skills.sh only discovers `skills/`, and `scripts/bootstrap` uninstalls anything listed here from each machine. To bring one back, move its folder back to `skills/` and rerun bootstrap.

| Skill | Archived | Why | Evidence |
|---|---|---|---|
| [retro](retro/) | 2026-12 | Replaced by `wrap-up`, which runs the same evidence-backed learnings step whenever a session ends, instead of waiting to be invoked. Its session-discovery and writing references moved to `skills/wrap-up/references/`. | 0 invocations Nov 1–Dec 9 2026, while "learnings from this?" was typed by hand; see [docs/plan.md](../docs/plan.md). |
| [squash-branch](squash-branch/) | 2026-12 | Folded into `sync-pr` as its optional squash step, keeping the backup ref, single-commit and tree-equality checks and the explicit lease. | 0 invocations Nov 1–Dec 9 2026; squashing was asked for in words instead. |
| [shy](shy/) | 2026-12 | Plain agents resolved every benchmark conflict as well without it, and `shy` made them slower. Its optional `/shy:*` Claude commands and their installers are in `shy/extras/`. | [benchmarks/shy/REPORT.md](../benchmarks/shy/REPORT.md): 96 runs, 100% correct and nothing lost in both arms on complex and horrendous tiers, median 32% slower with `shy`. |
