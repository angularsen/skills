# Agent Skills

Reusable open source agent skills for project-local coding workflows. Works with AI coding agents that support the [Agent Skills](https://skills.sh) convention, including Codex, Claude Code, Cursor, Windsurf, and similar tools.

## Set up a machine

From a long-lived clone (not an agent worktree), run once per machine:

```bash
git clone https://github.com/angularsen/skills ~/dev/my/skills
~/dev/my/skills/scripts/bootstrap.sh            # macOS / Linux
# Windows: .\scripts\bootstrap.ps1
```

It installs every skill in `skills/` globally for Claude Code and Codex, uninstalls skills moved to `archive/`, writes [global/AGENTS.md](global/AGENTS.md) into a managed block of `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md` (anything outside the block is kept, so put machine-specific notes there), and schedules a weekly update that pulls the clone and repeats those steps, and every two weeks records a `skill-usage` snapshot (counts only) in `~/.agents/metrics`. `bootstrap.sh status` shows what is installed; `--local` installs from the clone to try unpublished changes. See [docs/plan.md](docs/plan.md) for where this repo is heading and [candidates.md](candidates.md) for skills under consideration.

## Install

Install all skills from this repo:

```bash
npx skills add angularsen/skills
```

Install Shy into the current project:

```bash
npx skills add angularsen/skills --skill shy --agent claude-code codex
```

Install Shy globally for the current user:

```bash
npx skills add angularsen/skills --skill shy --agent claude-code codex --global
```

Adjust `--agent` for the tools you use, such as adding `cursor`. The Skills CLI also supports `--agent '*'`, but that installs to every known agent layout and is usually more than a project needs.

Claude Code can invoke installed skills directly with `/shy`. The older `/shy:resolve`, `/shy:analyze`, and `/shy:reset` command wrappers are Claude-specific and are not installed by `skills.sh`. To install those optional wrappers from a local clone:

```bash
# Project-local Claude commands
bash scripts/install-claude-shy-commands.sh --project /path/to/project
.\scripts\install-claude-shy-commands.ps1 -Project X:\path\to\project

# User-global Claude commands
bash scripts/install-claude-shy-commands.sh --user
.\scripts\install-claude-shy-commands.ps1 -User
```

## Ship, review and babysit

The PR workflow, from finished work to merged:

- **ship**: commit, review, open the PR, babysit, merge, report back (optionally on Slack) and wrap up. Merges by default ("full send"); say "full stop" to get it handed back instead. Stops only for decisions that need you, and posts before/after screenshots for UI changes.
- **review**: one independent reviewer from the other provider, picked from [reviewers.yaml](skills/review/reviewers.yaml), in up to 3 rounds (5 for risky changes) with a findings ledger. The budget running out is never approval.
- **council**: several reviewers in parallel, chosen for their strengths, for "council" or risky changes.
- **babysit-pr**: comments, bots, CI, conflicts and merge for existing PRs, waiting on PR events instead of polling.
- **sync-pr**: brings a PR up to date with its base and judges whether it still makes sense (continue, rework, close or decide). It also squashes on request, replacing `squash-branch` (archived).

The review helper needs Node.js and the reviewer's CLI (`codex` or `claude`) installed and signed in. Override the model ranking per machine with `~/.config/agent-skills/reviewers.yaml`.

## Agent cleanup

Install globally on any machine with an agent that supports skills:

```bash
npx skills add angularsen/skills --skill agent-cleanup --agent claude-code codex --global --yes
```

Invoke with `$agent-cleanup` in Codex, `/agent-cleanup` in Claude Code, or ask to clean up leftover agent processes. Uses available host tools on macOS, Linux, or Windows; no bundled daemon or cleanup dependency.

## Disk cleanup

Free disk from idle agent worktrees (build output only), package caches and Docker, and run it on a schedule. Install globally on each machine:

```bash
npx skills add angularsen/skills --skill disk-cleanup --agent claude-code codex --global --yes
```

Invoke with `$disk-cleanup` in Codex, `/disk-cleanup` in Claude Code, or ask to free disk space. The agent runs the bundled script, then asks before clearing package caches, removing whole worktrees or restarting Docker.

Set up periodic cleanup, every 6 hours by default, from the installed skill folder:

```bash
# macOS (launchd) or Linux (crontab)
bash ~/.agents/skills/disk-cleanup/scripts/schedule.sh install
```

```powershell
# Windows (Task Scheduler)
& "$HOME\.agents\skills\disk-cleanup\scripts\schedule.ps1" install
```

The scheduled run deletes only rebuildable build output (`node_modules`, `.next`, .NET `bin`/`obj`, native builds) in Git checkouts under `~/.t3/worktrees`, `~/.codex/worktrees` and `~/conductor/workspaces` that have been idle for 24 hours, and Docker images and build cache unused for 7 days. It never removes source, uncommitted changes, containers or volumes. Use `status` or `uninstall` in place of `install`, and run `cleanup.sh --dry-run` (`cleanup.ps1 -DryRun`) to preview.

## Wrap up

Close out an agent session: check what is truly outstanding (uncommitted work, open PRs, unanswered decisions, running deploys), recap it with recommended next steps, and offer to resolve, park or discard. Then it cleans up the session's worktree, processes and temp files, on discard saves unpushed commits, staged and unstaged changes and untracked non-ignored files to `~/.agents/wrap-up-trash` (deleted after 7 days by the next wrap-up or weekly update), proposes learnings for `AGENTS.md` or skills, and settles the T3 Code thread. It never archives sessions.

Trigger it with "wrap up", "settle" or "we done here?". It replaces `retro`, now in [archive/](archive/).

## Agent footer

Generates the `Agent-*` provenance footer (model, harness, host, session link) for commit messages and PR descriptions in repos without their own convention, in place of `Co-Authored-By`. The script is a copy of the one in my work wiki; `scripts/check-footer-parity.py` checks the code still matches.

## Slack voice

Post and reply on Slack on your behalf in your own tone, ending each message with a small italic note naming the agent, harness and session (the T3 Code thread title when available), e.g. `_🤖 Sendt av Claude Opus 5.5 for Andreas · T3 Code · «Kanseller med gebyr»_`. The tone lives in [references/voice.md](skills/slack-voice/references/voice.md); edit it to fit your own voice. Posting needs a Slack connector or MCP server in the agent.

```bash
npx --yes skills add angularsen/skills --skill slack-voice --agent claude-code codex --global --yes
```

Agents pick it up when asked to "reply on Slack" or "notify on Slack when deployed".

## Skills

| Skill | Description |
|-------|-------------|
| [wrap-up](skills/wrap-up/) | Recap, clean up and settle a finished agent session, with recovery and learnings |
| [agent-footer](skills/agent-footer/) | Agent-* provenance footer for commits and PRs in repos without their own |
| [agent-cleanup](skills/agent-cleanup/) | Reclaim CPU and memory from leftover agent sessions, dev servers, tests, and automation helpers |
| [disk-cleanup](skills/disk-cleanup/) | Free disk from idle agent worktrees, caches and Docker, manually or on a schedule (macOS, Linux, Windows) |
| [ship](skills/ship/) | Commit, review, PR, babysit, merge and report back, asking only for real decisions |
| [review](skills/review/) | Independent cross-provider review loop with a round budget and findings ledger |
| [council](skills/council/) | Several reviewer models in parallel for a thorough review |
| [babysit-pr](skills/babysit-pr/) | Drive existing PRs through comments, CI and conflicts to a squash merge |
| [sync-pr](skills/sync-pr/) | Update a PR with its base and check it still makes sense; squash on request |
| [skill-usage](skills/skill-usage/) | Count skill use and repeated instructions from transcripts; propose archive, merge or new skills |
| [clonvex-dev-setup](skills/clonvex-dev-setup/) | Bootstrap a Clerk + Convex project with local and cloud dev modes (framework-agnostic) |
| [slack-voice](skills/slack-voice/) | Post Slack messages in your voice with an agent/session footer |
| [shy](skills/shy/) | Analyze and resolve Git merge/rebase conflicts with generated 3-way diffs and careful rebase scope checks |

## Creating Skills

Each skill is a folder under `skills/` with a `SKILL.md` file:

```
skills/
└── my-skill/
    ├── SKILL.md           # Frontmatter + instructions (required)
    └── references/        # Supporting docs, examples (optional)
```

Initialize a new skill:

```bash
npx skills init skills/my-skill
```
