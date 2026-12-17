---
name: disk-cleanup
description: Reclaim disk space from leftover agent worktrees, build output, package caches and Docker on macOS, Linux or Windows, and set up periodic cleanup. Use when the disk is full or nearly full, a machine reports low space, or the user asks to free space or schedule cleanup.
---

# Disk cleanup

Free disk without losing work. Agent worktrees pile up build output (`node_modules`, .NET `bin`/`obj`, native builds) that is easy to rebuild, so remove that before considering anything else. For CPU or memory, use `agent-cleanup` instead.

## Scripts

`scripts/cleanup.sh` (macOS/Linux) and `scripts/cleanup.ps1` (Windows) are safe to run unattended:

- **Checkouts:** Git checkouts under `~/.t3/worktrees`, `~/.codex/worktrees` and `~/conductor/workspaces` are handled by default; `--root`/`-Root` replaces those. `--code-root`/`-CodeRoot` adds the folders where the user keeps repositories (such as `~/dev` or `X:\`): the linked worktrees of every repository up to three levels below it, wherever they live (`.claude/worktrees`, `.worktrees`, sibling folders); main checkouts are never cleaned. A checkout is idle when neither its Git index nor any non-build file changed in 24 hours. In idle checkouts the scripts delete only build output: `node_modules`, `.next`, `.turbo`, `.expo`, `.cxx`, `Pods`, .NET `bin`/`obj` next to a project file, and `android/build`, `android/app/build`, `android/.gradle`, `ios/build`. Source, Git data and uncommitted changes stay.
- **Docker:** Only if the daemon answers within 20 s. Removes images that no container uses and build cache older than 7 days. Containers, including stopped ones that a stack needs, and volumes are never touched.
- **Flags:** `--dry-run`/`-DryRun` lists the folders it would delete. A lock prevents overlapping runs.

`scripts/schedule.sh install|uninstall|status` (launchd on macOS, crontab on Linux) and `scripts/schedule.ps1 install|uninstall|status` (Task Scheduler) copy the cleanup script to a stable location and run it every 6 hours. Pass `--every-hours N` / `-EveryHours N`, and cleanup options after `--` / via `-CleanupArgs`. Always pass the user's code roots, or worktrees inside repositories are never cleaned: `schedule.sh install -- --code-root ~/dev` or `schedule.ps1 install -CleanupArgs '-CodeRoot', 'X:\'`. Rerun install after updating the skill.

## Inspect

1. Check free space first: `df -h ~` or `Get-PSDrive`. Below a few GB, tools hang, Docker included. Free space quickly before slower analysis.
2. Measure known locations rather than scanning the whole disk. Large trees take minutes, so run `du` in the background with a timeout and read partial results. Typical consumers:
   - agent worktree roots and their per-repo folders;
   - Docker's disk image: `~/Library/Containers/com.docker.docker/Data/vms/0/data/Docker.raw` on macOS, or `docker system df`;
   - package caches: `~/.npm`, the pnpm store, `~/Library/Caches/Yarn`, `~/.nuget/packages`, `~/.gradle`, `~/Library/Caches/CocoaPods`;
   - IDE and app caches under `~/Library/Caches` or `%LOCALAPPDATA%`;
   - iOS simulators and Xcode `DerivedData`.
3. Note checkouts with recent activity and running agent sessions, so you don't disturb them.

## Clean up

A request to free space authorizes the scripted cleanup: run it with the dry run first, then for real, in the background for large roots. Beyond that, the user must approve each of these, and you should say what each costs:

- **Package caches:** `npm cache clean --force`, `pnpm store prune`, `yarn cache clean`, `dotnet nuget locals all --clear`, `~/.gradle/caches`, CocoaPods. Low risk; the next install or build downloads again and is slower.
- **Xcode:** `DerivedData` and `xcrun simctl delete unavailable` (simulators whose iOS runtime is no longer installed and can't boot anyway). No risk. Erasing simulators that are in use deletes their apps and data, so only do that on request.
- **Whole worktrees:** remove a stale worktree only when it is clean (`git status`) and its branch is merged or pushed. Use `git worktree remove`, then `git worktree prune` in the main checkout. Never delete one that has uncommitted or unpushed work.
- **Reviewing a backlog of old worktrees:** many are dead-end prototypes, so don't keep everything. Judge each by age and maturity (a likely PR or an exploratory spike), and read its agent session to see where it left off. Report one line per worktree: session name, harness (T3 Code, Claude Code, Codex), the change in a sentence or two, and a recommendation. When you push a worktree's work to save it, tell its original session.
- **Docker when it doesn't respond:** this usually follows a full disk. Free space, then restart Docker Desktop and run the prune. A restart stops running containers, so ask first. Never run `docker system prune` or `--volumes` unasked; they delete stopped containers and data.
- **Browser and app caches:** suggest them, and let the user clear them in the app.

Never delete files the user created, repositories outside the agent roots, or anything a running process depends on.

## Verify

Compare free space before and after, and say what was removed, what will be rebuilt or downloaded on next use, and what is left that needs a decision. If the user wants recurring cleanup, install the schedule and show its status.
