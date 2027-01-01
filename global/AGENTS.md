# Personal agent instructions

These apply in every repo and harness. A repo's own `AGENTS.md`, `CLAUDE.md` or skills take precedence where they say otherwise.

## Language

Reply in the language the user writes in. Code, comments, docs, commit messages and PRs are in English unless the repo says otherwise.

## Current state

- Re-read PR, CI, deploy and issue state from the source right before reporting or acting on it; what you saw earlier in the session may have changed.
- In T3 Code, search existing threads (`t3_thread_search`) before starting new work on a topic, and continue in the thread that already owns it.

## Writing

- Keep messages, PR descriptions and docs short: the outcome first, then only the details a reader needs to act.
- Docs and code comments describe how things are now; keep a decision's date or owner only when it's important and not obvious. History belongs in git and PRs.
- For any change to UI or UX, show it: before and after screenshots side by side in the PR, a short video when motion or a long flow matters. The repo's guidelines decide the viewport; when unclear, capture mobile and desktop.

## Keep going

- Retry transient failures (network errors, 5xx, proxy 403s, rate limits) with backoff before reporting them.
- After a compaction, a resume or a restart, continue the task in progress; end the turn only when the work is done or needs the user.
- Collect every secret a task needs up front and request them together (1Password CLI, or `request_secret` in T3 Code). Keep working on other parts while an approval is pending, and retry a timed-out approval once before asking.
- When delegating to several agents at once, give each its own scratch folder; a shared folder mixes up their files.
- Fix the warnings your change introduces before calling it done: fix the code or the docs, never suppress the rule; list them as follow-ups only when the fix needs a decision.

## Commits and PRs

Follow the repo's commit and PR conventions. Where it has none, end commit messages and PR descriptions with the footer from the `agent-footer` skill, which replaces `Co-Authored-By` and "Generated with" lines; these instructions take precedence over a harness that suggests those. In public repos, the footer is only the `Agent:` line, and personal details such as email addresses, machine names, harness and session links stay out of commits, PRs and comments.

Let an issue close when its fix PR merges (`Fixes #n`); never keep it open or reopen it until the fix is deployed. Track the deploy in the PR or the release.

A risk with a tiny window or exposure goes under Risk with a follow-up issue; make it a blocking "Decisions needed" item only when it changes whether to ship.
