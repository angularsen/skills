#!/usr/bin/env python3
"""Count skill invocations and repeated user instructions in local agent transcripts.

Writes counts only, never message text:

    skill-usage.py [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--out DIR] [--machine NAME]
    skill-usage.py --if-due DAYS ...   # do nothing unless the newest snapshot is DAYS old
    skill-usage.py --publish ...       # then commit and push DIR when it is a git clone with a remote

Sources: Claude Code (CLAUDE_CONFIG_DIR or ~/.claude/projects) and Codex (CODEX_HOME or ~/.codex/sessions).
T3 Code runs Claude Code and Codex, so its threads are counted through their transcripts.
--until is exclusive and defaults to tomorrow (today included). The snapshot goes to DIR/<last day>-<machine>.json
(default DIR: ~/.agents/metrics). --since defaults to where this machine's newest snapshot ended, else 14 days back.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

# Named categories of repeated user instructions. Counted per user message; keep patterns narrow.
PHRASES = {
    "ship_babysit": r"\bship (it|this|and)\b|\bbabysit",
    "merge_go": r"\b(just merge|go ahead and merge|merge it|merge when|full send)\b",
    "dont_merge": r"\b(don'?t merge|do not merge|full stop)\b",
    "wrap_up": r"\b(settle|wrap[- ]up|we done|are we done|what'?s next)\b",
    "retry_resume": r"\b(retry|resume|try again|continue where)\b",
    "slack_report": r"\b(report|reply|post|notify|tell)\b[^.\n]{0,40}\bslack\b|\bslack thread\b",
    "shorter": r"\b(shorter|too long|too much detail|more concise|less verbose)\b",
    "screenshots": r"\b(screenshots?|before/after|visual proof)\b",
    "review_request": r"\b(get|run|do|request)( an?)?( independent| cross-provider| codex| claude)? review\b|\bcouncil\b",
}
PHRASE_RE = {k: re.compile(v, re.I) for k, v in PHRASES.items()}

SKILL_NAME = r"[a-z0-9][a-z0-9-]*(?::[a-z0-9-]+)?"
SLASH_RE = re.compile(r"<command-name>/(" + SKILL_NAME + r")</command-name>")
DOLLAR_RE = re.compile(r"(?<![\w$])\$([a-z][a-z0-9-]{2,}(?::[a-z0-9-]+)?)\b")
SKILL_MD_RE = re.compile(r"skills/(" + SKILL_NAME + r")/SKILL\.md")
# Wrappers the harnesses add around real user text.
NOT_USER = ("<environment_context", "<user_instructions", "# AGENTS.md", "<system-reminder", "<local-command",
            "<task-notification", "<turn_aborted", "Caveat:", "This session is being continued")


def parse_ts(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def iter_records(path: Path):
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue  # an active log can end mid-line


class Tally:
    def __init__(self, known: set[str]):
        self.known = known
        self.invocations: Counter = Counter()
        self.by_source: dict[str, Counter] = {}
        self.sessions: dict[str, set] = {}
        self.phrases: Counter = Counter()
        self.user_messages: Counter = Counter()
        self.session_count: Counter = Counter()

    def skill(self, name: str, how: str, session: str):
        self.invocations[name] += 1
        self.by_source.setdefault(name, Counter())[how] += 1
        self.sessions.setdefault(name, set()).add(session)

    def real_skills(self) -> list[str]:
        """Names invoked through the Skill tool or a SKILL.md read, or installed. Drops built-in slash
        commands and shell variables that only look like `/name` or `$name`."""
        return sorted(n for n in self.invocations
                      if n in self.known or n.split(":")[-1] in self.known
                      or self.by_source[n].keys() & {"tool", "read"})

    def user_text(self, text: str, harness: str, session: str):
        t = text.strip()
        if not t or t.startswith(NOT_USER):
            for m in SLASH_RE.finditer(t):
                self.skill(m.group(1), "slash", session)
            return
        self.user_messages[harness] += 1
        for m in SLASH_RE.finditer(t):
            self.skill(m.group(1), "slash", session)
        for m in DOLLAR_RE.finditer(t):
            self.skill(m.group(1), "dollar", session)
        for k, rx in PHRASE_RE.items():
            if rx.search(t):
                self.phrases[k] += 1


def in_window(ts, since, until):
    return ts is not None and since <= ts < until


def scan_claude(root: Path, since, until, tally: Tally):
    if not root.is_dir():
        return
    for path in root.rglob("*.jsonl"):
        if "subagents" in path.parts or dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc) < since:
            continue
        session = f"claude:{path.stem}"
        seen = False
        for r in iter_records(path):
            if not in_window(parse_ts(r.get("timestamp")), since, until):
                continue
            seen = True
            msg = r.get("message") or {}
            content = msg.get("content")
            if r.get("type") == "user" and not r.get("isMeta"):
                if isinstance(content, str):
                    tally.user_text(content, "claude", session)
                elif isinstance(content, list):
                    for b in content:
                        if isinstance(b, dict) and b.get("type") == "text":
                            tally.user_text(b.get("text", ""), "claude", session)
            elif r.get("type") == "assistant" and isinstance(content, list):
                for b in content:
                    if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Skill":
                        name = (b.get("input") or {}).get("skill")
                        if isinstance(name, str):
                            tally.skill(name.lstrip("/"), "tool", session)
        if seen:
            tally.session_count["claude"] += 1


def scan_codex(root: Path, since, until, tally: Tally):
    if not root.is_dir():
        return
    for path in root.rglob("rollout-*.jsonl"):
        if dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc) < since:
            continue
        session = f"codex:{path.stem}"
        seen = False
        for r in iter_records(path):
            if not in_window(parse_ts(r.get("timestamp")), since, until):
                continue
            seen = True
            p = r.get("payload") or {}
            if r.get("type") != "response_item":
                continue
            if p.get("type") == "message" and p.get("role") == "user":
                for c in p.get("content") or []:
                    if isinstance(c, dict) and c.get("type") == "input_text":
                        tally.user_text(c.get("text", ""), "codex", session)
            elif p.get("type") in ("function_call", "custom_tool_call"):
                args = p.get("arguments") or p.get("input") or ""
                for name in set(SKILL_MD_RE.findall(args if isinstance(args, str) else json.dumps(args))):
                    tally.skill(name, "read", session)
        if seen:
            tally.session_count["codex"] += 1


def installed_skills() -> set[str]:
    names = set()
    for d in (Path.home() / ".agents" / "skills", Path.home() / ".claude" / "skills"):
        if d.is_dir():
            names.update(p.name for p in d.iterdir() if (p / "SKILL.md").exists())
    return names


def newest_snapshot(out: Path, machine: str, before: dt.date | None = None):
    best = None
    for p in out.glob(f"*-{machine}.json"):
        try:
            d = dt.date.fromisoformat(p.name[:10])
        except ValueError:
            continue
        if (before is None or d < before) and (best is None or d > best[0]):
            best = (d, p)
    return best


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--out", default=str(Path.home() / ".agents" / "metrics"))
    ap.add_argument("--machine", default=re.sub(r"[^A-Za-z0-9-]", "-", platform.node().split(".")[0]) or "machine")
    ap.add_argument("--if-due", type=int, metavar="DAYS")
    ap.add_argument("--publish", action="store_true")
    a = ap.parse_args()

    out = Path(a.out).expanduser()
    until_d = dt.date.fromisoformat(a.until) if a.until else dt.date.today() + dt.timedelta(days=1)
    last_day = until_d - dt.timedelta(days=1)
    prev = newest_snapshot(out, a.machine, last_day)
    if a.if_due is not None and prev and (last_day - prev[0]).days < a.if_due:
        print(f"not due: last snapshot {prev[1]}")
        return 0
    if a.since:
        since_d = dt.date.fromisoformat(a.since)
    elif prev:
        since_d = dt.date.fromisoformat(json.loads(prev[1].read_text(encoding="utf-8"))["until"])
    else:
        since_d = until_d - dt.timedelta(days=14)
    utc = dt.timezone.utc
    since = dt.datetime.combine(since_d, dt.time(), utc)
    until = dt.datetime.combine(until_d, dt.time(), utc)

    known = installed_skills()
    tally = Tally(known)
    claude_home = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")).expanduser()
    codex_home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()
    scan_claude(claude_home / "projects", since, until, tally)
    scan_codex(codex_home / "sessions", since, until, tally)

    snap = {
        "schema": 1,
        "machine": a.machine,
        "since": since_d.isoformat(),
        "until": until_d.isoformat(),
        "sessions": dict(tally.session_count),
        "user_messages": dict(tally.user_messages),
        "skills": {
            name: {"invocations": n, "sessions": len(tally.sessions[name]), "by": dict(tally.by_source[name])}
            for name in tally.real_skills()
            for n in [tally.invocations[name]]
        },
        "unused_installed": sorted(s for s in known if s not in tally.invocations),
        "phrases": dict(sorted(tally.phrases.items())),
        "phrase_patterns": PHRASES,
    }
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{last_day.isoformat()}-{a.machine}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(snap, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    print(path)
    if a.publish:
        return publish(out, path)
    return 0


def publish(repo: Path, path: Path) -> int:
    def git(*args):
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if git("rev-parse", "--is-inside-work-tree").returncode != 0 or not git("remote").stdout.strip():
        print(f"not published: {repo} is not a git clone with a remote", file=sys.stderr)
        return 0
    steps = [("pull", "--rebase", "--quiet"), ("add", "--", path.name),
             ("commit", "--quiet", "-m", f"snapshot: {path.stem}"), ("push", "--quiet")]
    for step in steps:
        r = git(*step)
        if r.returncode != 0 and not (step[0] == "commit" and "nothing to commit" in r.stdout):
            print(f"publish failed at git {step[0]}: {r.stderr.strip() or r.stdout.strip()}", file=sys.stderr)
            return 1
    print(f"published to {git('remote', 'get-url', 'origin').stdout.strip()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
