#!/usr/bin/env python3
"""Print the italic agent note that ends a Slack message posted on the user's behalf.

Usage:
    slack-footer.py "Claude Opus 5.5"          # Claude: pass your model label
    slack-footer.py                            # Codex: label read from ~/.codex/config.toml
    slack-footer.py --lang en "Claude Opus 5.5"

Output (Slack markdown, one line):
    _🤖 Sendt av Claude Opus 5.5 for Andreas · T3 Code · «Session name»_

The session name is read at call time: the T3 Code thread title when the session
runs in T3 Code, else the provider's latest rename, auto title or first prompt.

Overrides: AGENT_MODEL_LABEL, AGENT_HARNESS_LABEL, AGENT_SESSION_ID,
AGENT_SESSION_NAME, SLACK_VOICE_OWNER. Exits non-zero rather than print a partial note.
"""

import glob
import json
import os
import re
import sqlite3
import subprocess
import sys

NAME_MAX = 60

CLAUDE_ENTRYPOINTS = {
    "cli": "Claude Code",
    "claude-desktop": "Claude Desktop",
    "desktop": "Claude Desktop",
    "vscode": "Claude Code (VS Code)",
    "jetbrains": "Claude Code (JetBrains)",
    "web": "Claude Code (web)",
    "sdk-ts": "Claude Agent SDK",
    "sdk-py": "Claude Agent SDK",
}
CODEX_ORIGINATORS = {"codex_cli_rs": "Codex CLI", "codex_cli": "Codex CLI"}
T3_BUNDLE = "com.t3tools.t3code"

TEXT = {
    "no": "Sendt av {label} for {owner}",
    "en": "Sent by {label} for {owner}",
}


def die(msg):
    print("slack-footer: " + msg, file=sys.stderr)
    sys.exit(1)


def clean(text):
    """One line, no characters that break Slack italics or the guillemets."""
    if not text:
        return ""
    text = re.sub(r"[_*`~«»]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[: NAME_MAX - 1] + "…" if len(text) > NAME_MAX else text


def t3_thread_title(session_id):
    """T3 Code's live thread title, matched on the provider session id in its resume cursor."""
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
    matches = glob.glob(os.path.expanduser("~/.claude/projects/*/%s.jsonl" % session_id))
    if not matches:
        return ""
    custom = auto = first = ""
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
                elif not first and '"type":"user"' in line:
                    try:
                        content = json.loads(line).get("message", {}).get("content")
                    except ValueError:
                        continue
                    if isinstance(content, str):
                        first = content
                    elif isinstance(content, list):
                        first = next((p.get("text", "") for p in content
                                      if isinstance(p, dict) and p.get("type") == "text"), "")
    except OSError:
        return ""
    return custom or auto or first


def codex_session(codex_home, session_id):
    rollouts = sorted(
        glob.glob(os.path.join(codex_home, "sessions", "**", "rollout-*.jsonl"), recursive=True),
        key=os.path.getmtime, reverse=True,
    )
    if session_id:
        rollouts = [r for r in rollouts if session_id in r] or rollouts
    if not rollouts:
        return session_id, ""
    originator = ""
    try:
        with open(rollouts[0], encoding="utf-8") as fh:
            payload = json.loads(fh.readline()).get("payload", {})
        session_id = session_id or payload.get("session_id", "")
        originator = payload.get("originator", "")
    except (OSError, ValueError):
        pass
    return session_id, originator


def codex_title(codex_home, session_id):
    title = ""
    try:
        with open(os.path.join(codex_home, "session_index.jsonl"), encoding="utf-8") as fh:
            for line in fh:
                if session_id in line:
                    try:
                        entry = json.loads(line)
                    except ValueError:
                        continue
                    if entry.get("id") == session_id and entry.get("thread_name"):
                        title = entry["thread_name"]
    except OSError:
        pass
    return title


def codex_label(codex_home):
    model = effort = ""
    try:
        with open(os.path.join(codex_home, "config.toml"), encoding="utf-8") as fh:
            for line in fh:
                m = re.match(r'^model\s*=\s*"([^"]+)"', line)
                if m and not model:
                    model = m.group(1)
                m = re.match(r'^model_reasoning_effort\s*=\s*"([^"]+)"', line)
                if m and not effort:
                    effort = m.group(1)
    except OSError:
        pass
    return "Codex %s" % model if model else ""


def owner():
    name = os.environ.get("SLACK_VOICE_OWNER", "")
    if not name:
        name = subprocess.run(["git", "config", "--global", "user.name"],
                              capture_output=True, text=True).stdout.strip().split(" ")[0]
    if not name:
        die("could not determine the user's name; set SLACK_VOICE_OWNER")
    return name


def main():
    args = sys.argv[1:]
    lang = "no"
    if args[:1] == ["--lang"]:
        if len(args) < 2 or args[1] not in TEXT:
            die("--lang must be one of: " + ", ".join(TEXT))
        lang, args = args[1], args[2:]
    label = (args[0] if args else "") or os.environ.get("AGENT_MODEL_LABEL", "")
    harness = os.environ.get("AGENT_HARNESS_LABEL", "")
    session_id = os.environ.get("AGENT_SESSION_ID", "")
    name = os.environ.get("AGENT_SESSION_NAME", "")
    in_t3 = os.environ.get("__CFBundleIdentifier", "") == T3_BUNDLE
    codex_home = os.environ.get("CODEX_HOME", os.path.expanduser("~/.codex"))

    if os.environ.get("CLAUDECODE") or os.environ.get("CLAUDE_CODE_SESSION_ID"):
        session_id = session_id or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
        if not label:
            die("pass your model label, e.g. 'Claude Opus 5.5'")
        t3_name = t3_thread_title(session_id)
        if not harness:
            entry = os.environ.get("CLAUDE_CODE_ENTRYPOINT", "")
            harness = "T3 Code" if (in_t3 or t3_name) else CLAUDE_ENTRYPOINTS.get(entry, "Claude Code")
        name = name or t3_name or (claude_title(session_id) if session_id else "")
    elif os.environ.get("CODEX_THREAD_ID") or os.path.isdir(os.path.join(codex_home, "sessions")):
        session_id, originator = codex_session(codex_home, session_id or os.environ.get("CODEX_THREAD_ID", ""))
        t3_name = t3_thread_title(session_id)
        if not harness:
            harness = "T3 Code" if (in_t3 or t3_name) else CODEX_ORIGINATORS.get(originator, "Codex")
        name = name or t3_name or (codex_title(codex_home, session_id) if session_id else "")
        label = label or codex_label(codex_home)
        if not label:
            die("could not read the Codex model; pass a label")
    elif not (label and harness):
        die("not running inside a recognized coding agent; set AGENT_MODEL_LABEL and AGENT_HARNESS_LABEL")

    label, name = clean(label), clean(name)
    parts = [TEXT[lang].format(label=label, owner=clean(owner())), clean(harness)]
    if name:
        parts.append("«%s»" % name)
    print("_🤖 %s_" % " · ".join(parts))


if __name__ == "__main__":
    main()
