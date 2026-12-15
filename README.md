# Agent Skills

Reusable open source agent skills for project-local coding workflows. Works with AI coding agents that support the [Agent Skills](https://skills.sh) convention, including Codex, Claude Code, Cursor, Windsurf, and similar tools.

## Set up a machine

From a long-lived clone (not an agent worktree), run once per machine:

```bash
git clone https://github.com/angularsen/skills ~/dev/my/skills
~/dev/my/skills/scripts/bootstrap.sh            # macOS / Linux
# Windows: .\scripts\bootstrap.ps1
```

It installs every skill in `skills/` globally for Claude Code and Codex, uninstalls skills moved to `archive/`, writes [global/AGENTS.md](global/AGENTS.md) into a managed block of `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md` (anything outside the block is kept, so put machine-specific notes there), and schedules a weekly update that pulls the clone and repeats those steps. `bootstrap.sh status` shows what is installed; `--local` installs from the clone to try unpublished changes. See [docs/plan.md](docs/plan.md) for where this repo is heading and [candidates.md](candidates.md) for skills under consideration.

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

Install Babysit PR globally for Codex and Claude Code on each machine:

```bash
npx skills add angularsen/skills --skill babysit-pr --agent claude-code codex --global --yes
```

Invoke with `$babysit-pr` in Codex, `/babysit-pr` in Claude Code, or ask “babysit these PRs.” It infers PRs from the session or accepts URLs, coordinates an independent reviewer from the other provider, addresses feedback and CI, and defaults to handing the result back for user re-review. Auto-complete requires your authorization.

The reviewer helper needs Node.js and the selected reviewer CLI (`codex` or `claude`) installed and authenticated on that machine. GitHub/Azure access uses the author's existing tools or authenticated CLI. Paths and frontier model IDs are resolved on the host; no machine-specific configuration or credentials ship with the skill. The installed Claude skill provides its own slash command, so no extra command wrapper is needed.

Update the installed copy later with:

```bash
npx skills update babysit-pr --global --yes
```

Claude Code can invoke installed skills directly with `/shy`. The older `/shy:resolve`, `/shy:analyze`, and `/shy:reset` command wrappers are Claude-specific and are not installed by `skills.sh`. To install those optional wrappers from a local clone:

```bash
# Project-local Claude commands
bash scripts/install-claude-shy-commands.sh --project /path/to/project
.\scripts\install-claude-shy-commands.ps1 -Project X:\path\to\project

# User-global Claude commands
bash scripts/install-claude-shy-commands.sh --user
.\scripts\install-claude-shy-commands.ps1 -User
```

## Squash branch

Install globally:

```bash
npx skills add angularsen/skills --skill squash-branch --agent claude-code codex --global --yes
```

Invoke with `$squash-branch` in Codex, `/squash-branch` in Claude Code, or ask to “merge latest main and squash this feature branch.” It checkpoints and integrates changed submodule branches too, preserves recovery refs, and checks protected branches before an authorized force-with-lease push. Requires Git and authenticated remote access to publish. Host metadata checks are reserved for unclear default branches or conflicting protection information.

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
| [babysit-pr](skills/babysit-pr/) | Coordinate cross-provider PR review, fixes, CI and re-review with a user-controlled completion policy |
| [clonvex-dev-setup](skills/clonvex-dev-setup/) | Bootstrap a Clerk + Convex project with local and cloud dev modes (framework-agnostic) |
| [slack-voice](skills/slack-voice/) | Post Slack messages in your voice with an agent/session footer |
| [squash-branch](skills/squash-branch/) | Checkpoint, merge main, squash feature/submodule branches and publish with explicit leases |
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
