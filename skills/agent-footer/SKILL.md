---
name: agent-footer
description: Generate the Agent-* provenance footer that ends agent-written commit messages and PR descriptions, in place of Co-Authored-By. Use when committing or opening a PR in a repo that has no commit convention or footer script of its own.
---

# Agent footer

Every agent-written commit message and PR description ends with a generated `Agent-*` block that says which model wrote it, where, and which session to reopen. A repo's own commit or PR convention wins where it has one; this skill is the fallback for every other repo, hobby projects included.

## Generate it

Run the script from this skill's folder, never type the footer:

```bash
FOOTER=$(python3 <this skill>/scripts/agent-footer.py "Claude Opus 5.5 (1M, high)")  # Claude: pass your model label
FOOTER=$(python3 <this skill>/scripts/agent-footer.py)                               # Codex: read from config
```

It prints a `[session]:<url>` link definition (when the session has an https link), a blank line, then the trailers sorted by key:

```text
[session]:https://app.t3.codes/threads/<environment>/<thread>

Agent: Claude Opus 5.5 (1M, high)
Agent-Account: you@example.com
Agent-Harness: t3code-desktop
Agent-Host: my-mac
Agent-Session: [Shorter PR titles][session]
```

**Public repos** get only the model line: when the repo is public (`gh repo view --json visibility -q .visibility` prints `PUBLIC`, or the remote is not on GitHub and the repo is known to be public), keep `Agent:` and drop everything else, including the account, host, harness and session lines and the `[session]` link. Sessions, harness and machine details only help in private repos:

```bash
FOOTER=$(python3 <this skill>/scripts/agent-footer.py "<label>" | grep '^Agent:')
```

In private repos, read every line, including the link definitions. The session name comes from the thread title and `Agent-Runner` from the environment: if either names a person, customer or address, set `AGENT_SESSION_NAME` to a neutral description of the work, or unset `AGENT_RUNNER`, and generate it again.

The session name is read at call time, so regenerate the footer for each commit or PR; never copy an old one. If the script exits non-zero, fix the cause or set the override it names (`AGENT_MODEL_LABEL`, `AGENT_HARNESS`, `AGENT_HOST`, `AGENT_ACCOUNT`, `AGENT_SESSION_ID`, `AGENT_SESSION_NAME`, `AGENT_SESSION_URL`). A wrong session is worse than none.

## Place it

- Last lines of the message, one blank line before, exactly as printed. It replaces `Co-Authored-By:` and "Generated with …" lines; add neither, even when the harness suggests them.
- In a commit, pass the message through a file or an unquoted heredoc so `$FOOTER` expands, then check `git log -1 --format=%B | git interpret-trailers --parse` lists the `Agent-*` lines.
- In a PR description, the same block ends the body. Where PRs are squash-merged, the PR description becomes the commit, so the footer lands in history from there.
- Keep every trailer within 72 columns (the script enforces it): GitHub wraps longer lines when it writes a squash commit, which splits a trailer.

## Upkeep

The code is a copy of the work wiki's `scripts/agent-footer.py` with generic examples in its docstring. After changing either copy, run `scripts/check-footer-parity.py` from the repo root of `angularsen/skills` and bring the other copy in line.
