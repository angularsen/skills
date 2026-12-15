---
name: skill-usage
description: Measure which agent skills are actually used and which instructions the user keeps repeating, from local Claude Code and Codex transcripts, as counts only; compare with earlier snapshots and propose skills to archive, merge, improve or add. Use for "skill usage", "which skills do I use", "evaluate my skills", and the two-weekly skills review.
---

# Skill usage

Skills earn their place with evidence. This skill counts, compares and proposes; the user decides.

## 1. Snapshot

Run `python3 scripts/skill-usage.py --publish` (from this skill's folder). It scans this machine's Claude Code and Codex transcripts since its last snapshot (else 14 days), and writes `~/.agents/metrics/<date>-<machine>.json` with:

- per skill: invocations, sessions, and how (`tool` Skill call, `slash` command, `dollar` mention, `read` of its SKILL.md);
- installed skills with no invocations;
- per phrase category (ship/babysit, merge go-ahead, don't merge, wrap up, retry/resume, Slack report, "shorter", screenshots, review requests): how many user messages matched.

Counts only: never copy message text into a snapshot, a report or a commit. With `--publish` the snapshot is committed and pushed when `~/.agents/metrics` is a clone of the private metrics repo. The bootstrap's weekly update runs it with `--if-due 14`, so each machine adds a snapshot every two weeks.

## 2. Compare

Pull the metrics repo, then read every machine's newest snapshot, the ones before them, and `baseline-*.json`. Sum machines for the same period. Look for:

- **Archive:** a skill from this repo with no invocations across all machines for two consecutive snapshots (about four weeks), installed for at least that long.
- **Merge:** skills that are almost always invoked in the same sessions, or that overlap in purpose.
- **Improve:** a phrase category still high while its answering skill exists (the skill is not triggering, or not doing the job); a skill invoked often but followed by the same correction.
- **New skill:** a phrase category with no answering skill that matched in at least 10 messages in a period.

The counts are pattern-based. Prompts that a parent agent writes to a delegated child count as user messages, and a reviewer agent reading a repository skill counts as `read`. Treat them as signals and look at the sessions behind a surprising number before proposing on it.

## 3. Propose

Report in a short table: skill or category, the numbers (this period vs previous vs baseline), the proposal, and why. Recommend; do not act. On approval:

- archive: `git mv skills/<name> archive/<name>` in this repository's PR, with the numbers in the PR description; the bootstrap uninstalls it on the next update;
- delete: only on an explicit decision, never as part of archiving;
- new or improved skills: follow the repository's evidence rule (cite the counts in the PR).

Skills from other repositories (work repos, plugins) are reported, never changed here.
