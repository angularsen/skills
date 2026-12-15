#!/usr/bin/env python3
"""Print the agent provenance footer for commit messages and PR descriptions.

Usage:
    scripts/agent-footer.py "Claude Opus 5 (1M, high)"   # Claude: pass your model label
    scripts/agent-footer.py                              # Codex: label read from config.toml

Output, pasted verbatim at the end of a commit message or PR description:

    [session]:https://app.t3.codes/threads/<environment id>/<thread id>

    Agent: Claude Opus 5 (1M, high)
    Agent-Account: you@example.com
    Agent-Harness: t3code-desktop
    Agent-Host: my-mac
    Agent-Runner: my-bot | nightly | build-failure
    Agent-Session: [Standardize PR Attribution Footer][session]

The trailers are sorted by key. A deep link GitHub would not make clickable
(Codex outside T3) is written as is, with the name beside it; a session with no
link at all (Claude CLI) gets its id instead:

    Agent-Session: codex://threads/01a1e00d-1b8c-7a11-8dd3-e5f0c02bd389
    Agent-Session-Name: `Investigate a cache-staleness bug`

    Agent-Session-ID: `659535bb-ac93-4be6-8001-3d142a99cb98`
    Agent-Session-Name: `Standardize PR Attribution Footer`

Every trailer line fits in LINE_MAX columns. When GitHub writes a squash commit
from the PR description (web UI, auto-merge), it hard-wraps longer lines at their
spaces, including the one after the key, which splits a trailer. The session name
is shortened to fit, a long runner trigger URL becomes a `[trigger]` link like the
session's, and anything else too long makes the script fail.

The session link is a Markdown reference definition with no space after the colon:
GitHub cannot wrap it, hides it on the PR page and links the session name to it,
and it stays copyable in `git log`. It is a separate paragraph above the trailers,
because `git interpret-trailers` only parses the last paragraph. Only an https link
is written this way; a deep link GitHub would not make clickable (codex://) is a
plain `Agent-Session:` trailer instead, and a session with no link (Claude CLI) has
neither.

The session name is resolved at call time, so a rename is picked up: T3 Code's
thread title, else the provider's latest rename, else the first prompt.

`Agent-Runner` only appears when AGENT_RUNNER is set — that env var already holds
the full `<runner id> | <runbook> | <trigger>` string, so a human-started session
stays free of the trailer. When it is too long and the trigger is a URL, the URL
moves to a `[trigger]:<url>` definition beside the session's.

Overrides: AGENT_MODEL_LABEL, AGENT_HARNESS, AGENT_HOST, AGENT_ACCOUNT,
AGENT_SESSION_ID, AGENT_SESSION_NAME, AGENT_SESSION_URL, AGENT_RUNNER.
Exits non-zero rather than printing a partial footer.

Personal copy in angularsen/skills (skills/agent-footer). The code is kept identical
to the work wiki's copy; scripts/check-footer-parity.py compares them, ignoring
docstrings and comments.
"""

import base64
import glob
import json
import os
import re
import sqlite3
import subprocess
import sys

# GitHub hard-wraps a composed squash commit body at 72 columns.
LINE_MAX = 72
LINK_LABEL = "session"
T3_APP_URL = "https://app.t3.codes/threads/%s/%s"

# Harness ids reported by the agents, mapped to the label we record.
CLAUDE_ENTRYPOINTS = {
    "cli": "claude-cli",
    "claude-desktop": "claude-desktop",
    "desktop": "claude-desktop",
    "vscode": "claude-vscode",
    "jetbrains": "claude-jetbrains",
    "web": "claude-web",
    "sdk-ts": "claude-sdk",
    "sdk-py": "claude-sdk",
}
BUNDLE_HARNESS = {"com.t3tools.t3code": "t3code-desktop"}
CODEX_ORIGINATORS = {"codex_cli_rs": "codex-cli", "codex_cli": "codex-cli"}


def die(msg):
    print("agent-footer: " + msg, file=sys.stderr)
    sys.exit(1)


def width(text):
    """Columns as GitHub counts them when wrapping: code points (measured on a GitHub squash merge)."""
    return len(text)


def fit(prefix, text, suffix):
    """Collapse a session title to one line that fits LINE_MAX with its prefix and suffix.

    Strips characters that would break the field: a backtick ends the code span,
    brackets would end the link text and a backslash would escape the closing one.
    """
    text = re.sub(r"\s+", " ", re.sub(r"[`\[\]\\]", "", text or "")).strip()
    if width(prefix + text + suffix) <= LINE_MAX:
        return text
    while text and width(prefix + text + "..." + suffix) > LINE_MAX:
        text = text[:-1]
    return text.rstrip() + "..."


def host():
    if os.environ.get("AGENT_HOST"):
        return os.environ["AGENT_HOST"]
    for cmd in (["scutil", "--get", "LocalHostName"], ["hostname", "-s"], ["hostname"]):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            continue
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    die("could not determine the host name; set AGENT_HOST")


def t3_thread(session_id):
    """T3 Code's (thread id, live title) for a provider session, or ("", "").

    Read at call time, so a rename in the sidebar is picked up. T3 records each
    provider's native session id in the provider thread's payload; matching on it
    avoids the ambiguity of several threads sharing one worktree. The match is
    exact: the payload also holds command text, which can mention other ids.
    """
    db = os.path.expanduser("~/.t3/userdata/statev2.sqlite")
    if not session_id or not os.path.isfile(db):
        return "", t3_legacy_title(session_id)
    try:
        con = sqlite3.connect("file:%s?mode=ro" % db, uri=True, timeout=2)
        row = con.execute(
            "select t.thread_id, t.title "
            "from orchestration_v2_projection_provider_threads p "
            "join orchestration_v2_projection_threads t on t.thread_id = p.thread_id "
            "where t.deleted_at is null "
            "and json_extract(p.payload_json, '$.nativeThreadRef.nativeId') = ? "
            "order by p.updated_at desc limit 1",
            (session_id,),
        ).fetchone()
    except sqlite3.Error:
        row = None
    return (row[0], row[1] or "") if row else ("", t3_legacy_title(session_id))


def t3_environment_id():
    try:
        with open(os.path.expanduser("~/.t3/userdata/environment-id"), encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def t3_legacy_title(session_id):
    """Thread title from T3's pre-v2 state.sqlite, for installs not yet migrated."""
    db = os.path.expanduser("~/.t3/userdata/state.sqlite")
    if not session_id or not os.path.isfile(db):
        return ""
    try:
        con = sqlite3.connect("file:%s?mode=ro" % db, uri=True, timeout=2)
        rows = con.execute(
            "select r.resume_cursor_json, t.title "
            "from provider_session_runtime r "
            "join projection_threads t on t.thread_id = r.thread_id "
            "where t.deleted_at is null and r.resume_cursor_json like ? "
            "order by r.last_seen_at desc",
            ("%" + session_id + "%",),
        ).fetchall()
    except sqlite3.Error:
        return ""
    for cursor, title in rows:
        try:
            cursor = json.loads(cursor)
        except (TypeError, ValueError):
            continue
        if session_id in (cursor.get("threadId"), cursor.get("resume")) and title:
            return title
    return ""


def claude_title(session_id):
    """Claude Code's own session name: latest rename, else auto title, else first prompt.

    `/rename` appends a `custom-title` entry and Claude appends `ai-title` entries,
    so the last one of each wins. Lines are substring-checked before parsing,
    which keeps a full scan of a large transcript cheap.
    """
    matches = glob.glob(
        os.path.expanduser("~/.claude/projects/*/%s.jsonl" % session_id)
    )
    if not matches:
        return ""
    custom = auto = first_prompt = ""
    try:
        with open(matches[0], encoding="utf-8") as fh:
            for line in fh:
                if '"custom-title"' in line or '"ai-title"' in line:
                    try:
                        entry = json.loads(line)
                    except ValueError:
                        continue
                    custom = entry.get("customTitle") or custom
                    auto = entry.get("aiTitle") or auto
                elif not first_prompt and '"type":"user"' in line:
                    first_prompt = claude_prompt_text(line)
    except OSError:
        return ""
    return custom or auto or first_prompt


def claude_prompt_text(line):
    try:
        content = json.loads(line).get("message", {}).get("content")
    except ValueError:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                return part.get("text", "")
    return ""


def jwt_email(token):
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload)).get("email", "")
    except Exception:
        return ""


def rollout_id(path):
    """The session id in a rollout file name: rollout-<timestamp>-<uuid>.jsonl."""
    m = re.search(r"-([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.jsonl$",
                  os.path.basename(path))
    return m.group(1) if m else ""


def codex_session_meta(codex_home, session_id):
    """Read (session_id, originator, rollout path) from the newest or named rollout."""
    rollouts = sorted(
        glob.glob(os.path.join(codex_home, "sessions", "**", "rollout-*.jsonl"),
                  recursive=True),
        key=os.path.getmtime,
        reverse=True,
    )
    if session_id:
        # Only the rollout of exactly this session; an overridden id may have none.
        rollouts = [r for r in rollouts if rollout_id(r) == session_id]
    if not rollouts:
        return session_id, "", ""
    path = rollouts[0]
    originator = ""
    try:
        with open(path, encoding="utf-8") as fh:
            meta = json.loads(fh.readline())
        payload = meta.get("payload", {})
        session_id = session_id or payload.get("session_id", "")
        originator = payload.get("originator", "")
    except (OSError, ValueError):
        session_id = session_id or os.path.basename(path)[-42:-6]

    return session_id, originator, path


def codex_title(codex_home, session_id, rollout):
    """Codex's own session name: latest rename, else first prompt.

    Renames append to session_index.jsonl, so the last matching line wins.
    """
    title = ""
    index = os.path.join(codex_home, "session_index.jsonl")
    try:
        with open(index, encoding="utf-8") as fh:
            for line in fh:
                if session_id not in line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if entry.get("id") == session_id and entry.get("thread_name"):
                    title = entry["thread_name"]
    except OSError:
        pass
    return title or (codex_first_prompt(rollout) if rollout else "")


def codex_first_prompt(path):
    """Fall back to the first real user message in the rollout."""
    try:
        with open(path, encoding="utf-8") as fh:
            for _ in range(400):
                line = fh.readline()
                if not line:
                    break
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                payload = entry.get("payload") or {}
                if payload.get("type") != "message" or payload.get("role") != "user":
                    continue
                text = "".join(
                    part.get("text", "") for part in (payload.get("content") or [])
                ).strip()
                # Codex injects context blocks (<recommended_plugins>, ..., and the
                # AGENTS.md instructions) as user turns; the first other one is the prompt.
                if text and not text.startswith(("<", "# AGENTS.md instructions")):
                    return text
    except OSError:
        pass
    return ""


def main():
    label = (sys.argv[1] if len(sys.argv) > 1 else "") or os.environ.get(
        "AGENT_MODEL_LABEL", ""
    )
    harness = os.environ.get("AGENT_HARNESS", "")
    session_id = os.environ.get("AGENT_SESSION_ID", "")
    t3_id = web_url = ""
    name = os.environ.get("AGENT_SESSION_NAME", "")
    account = os.environ.get("AGENT_ACCOUNT", "")
    codex_home = os.environ.get("CODEX_HOME", os.path.expanduser("~/.codex"))
    bundle = os.environ.get("__CFBundleIdentifier", "")

    if os.environ.get("CLAUDECODE") or os.environ.get("CLAUDE_CODE_SESSION_ID"):
        session_id = session_id or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
        if not session_id:
            die("CLAUDE_CODE_SESSION_ID is not set")
        if not label:
            die("pass your model label, e.g. 'Claude Opus 5 (1M, high)'")
        if not harness:
            entry = os.environ.get("CLAUDE_CODE_ENTRYPOINT", "")
            harness = BUNDLE_HARNESS.get(bundle) or CLAUDE_ENTRYPOINTS.get(
                entry, "claude-" + entry if entry else "claude-cli"
            )
        t3_id, t3_title = t3_thread(session_id)
        if not name:
            name = t3_title or claude_title(session_id)
        remote = os.environ.get("CLAUDE_CODE_REMOTE_SESSION_ID", "")
        if remote.startswith("session_"):
            web_url = "https://claude.ai/code/" + remote
        if not account:
            config = os.path.join(
                os.environ.get("CLAUDE_CONFIG_DIR", os.path.expanduser("~")),
                ".claude.json",
            )
            try:
                with open(config, encoding="utf-8") as fh:
                    account = json.load(fh).get("oauthAccount", {}).get(
                        "emailAddress", ""
                    )
            except (OSError, ValueError):
                pass

    elif os.environ.get("CODEX_THREAD_ID") or os.path.isdir(
        os.path.join(codex_home, "sessions")
    ):
        session_id = session_id or os.environ.get("CODEX_THREAD_ID", "")
        session_id, originator, rollout = codex_session_meta(codex_home, session_id)
        if not session_id:
            die("no Codex session found under %s/sessions" % codex_home)
        if not harness:
            harness = BUNDLE_HARNESS.get(bundle) or CODEX_ORIGINATORS.get(
                originator, originator.replace("_", "-") if originator else "codex-cli"
            )
        t3_id, t3_title = t3_thread(session_id)
        if not name:
            name = t3_title or codex_title(codex_home, session_id, rollout)
        if rollout and rollout_id(rollout) == session_id:
            # Only a real Codex session opens in the Codex app; an overridden id may not be one.
            web_url = "codex://threads/" + session_id
        if not label:
            config = os.path.join(codex_home, "config.toml")
            model = effort = ""
            try:
                with open(config, encoding="utf-8") as fh:
                    for line in fh:
                        m = re.match(r'^model\s*=\s*"([^"]+)"', line)
                        if m and not model:
                            model = m.group(1)
                        m = re.match(r'^model_reasoning_effort\s*=\s*"([^"]+)"', line)
                        if m and not effort:
                            effort = m.group(1)
            except OSError:
                pass
            if not model:
                die("could not read model from %s; pass a label explicitly" % config)
            label = "Codex %s%s" % (model, " (%s)" % effort if effort else "")
        if not account:
            try:
                with open(os.path.join(codex_home, "auth.json"), encoding="utf-8") as fh:
                    account = jwt_email(json.load(fh)["tokens"]["id_token"])
            except (OSError, ValueError, KeyError):
                pass
    else:
        die("not running inside a recognized coding agent")

    if "\n" in label or "|" in label:
        die("model label must be a single line without '|': %s" % label)

    if not account:
        # Last resort only: the committer identity, which a worktree can leave stale.
        account = subprocess.run(
            ["git", "config", "user.email"], capture_output=True, text=True
        ).stdout.strip()
    if not account:
        die("could not determine the agent account; set AGENT_ACCOUNT")

    url = os.environ.get("AGENT_SESSION_URL", "")
    if not url and t3_id and t3_environment_id():
        url = T3_APP_URL % (t3_environment_id(), t3_id)
    url = url or web_url
    if re.search(r"\s", url):
        die("session url must not contain whitespace: %s" % url)
    linked = url.startswith("https://")

    # Trailers are sorted by key, so every footer reads the same way.
    lines = [
        "Agent: %s" % label,
        "Agent-Account: %s" % account,
        "Agent-Harness: %s" % harness,
        "Agent-Host: %s" % host(),
    ]
    definitions = []
    if linked:
        # The link must stay one unbroken line; GitHub wraps only at spaces.
        definitions.append("[%s]:%s" % (LINK_LABEL, url))
    runner = os.environ.get("AGENT_RUNNER", "")
    if runner:
        line = "Agent-Runner: %s" % runner
        head, sep, trigger = runner.rpartition("|")
        if width(line) > LINE_MAX and sep and re.match(r"https?://\S+$", trigger.strip()):
            # A long trigger URL moves to a definition, like the session link.
            definitions.append("[trigger]:%s" % trigger.strip())
            line = "Agent-Runner: %s| [trigger]" % head
        lines.append(line)
    if linked:
        # The link opens the session, so it replaces the id and name trailers.
        prefix, suffix = "Agent-Session: [", "][%s]" % LINK_LABEL
        lines.append(prefix + (fit(prefix, name, suffix) or harness) + suffix)
    else:
        if url:
            lines.append("Agent-Session: %s" % url)
        if session_id not in url:
            lines.append("Agent-Session-ID: `%s`" % session_id)
        prefix, suffix = "Agent-Session-Name: `", "`"
        shown = fit(prefix, name, suffix)
        if shown:
            lines.append(prefix + shown + suffix)
    for line in lines:
        # GitHub would wrap it at a space, at the latest the one after the key.
        if width(line) > LINE_MAX:
            die("%d columns, GitHub would wrap this trailer: %s" % (width(line), line))

    if definitions:
        print("\n".join(definitions))
        print()
    print("\n".join(lines))


if __name__ == "__main__":
    main()
