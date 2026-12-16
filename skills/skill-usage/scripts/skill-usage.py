#!/usr/bin/env python3
"""Count skill invocations and repeated user instructions in local agent transcripts.

Writes counts only, never message text:

    skill-usage.py [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--out DIR] [--machine NAME]
    skill-usage.py --if-due DAYS ...   # skip the snapshot unless this machine's newest is DAYS old
    skill-usage.py --publish ...       # then commit and push every unpublished snapshot

Sources: Claude Code (CLAUDE_CONFIG_DIR or ~/.claude/projects) and Codex (CODEX_HOME or ~/.codex/sessions).
T3 Code runs Claude Code and Codex, so its threads are counted through their transcripts.

Days are UTC. --until is exclusive and defaults to today, so a snapshot covers whole finished days; it is
saved as DIR/<last day>-<machine>.json (DIR defaults to ~/.agents/metrics). --since defaults to where this
machine's previous snapshot ended, else 14 days back.

--publish only pushes to a private GitHub repo: SKILLS_METRICS_REPO (owner/name, default
<your GitHub login>/agent-metrics), checked with gh. When DIR is not yet a clone, it clones the repo first (keeping
what is already in DIR), so earlier snapshots from this machine set the window. It commits only snapshot files
and fails closed: no gh, no access, a public repo, another remote or unexpected staged changes mean no push.
"""
from __future__ import annotations

import argparse
import datetime as dt
import itertools
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

# Named categories of repeated user instructions, counted once per user message. Keep patterns narrow.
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

# Only names shaped like skill identifiers reach a snapshot, so no free text can become a key.
VALID_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}(?::[a-z0-9][a-z0-9-]{0,63})?$")
NAME = r"[a-z0-9][a-z0-9-]*(?::[a-z0-9-]+)?"
SLASH_RE = re.compile(r"<command-name>/(" + NAME + r")</command-name>")
DOLLAR_RE = re.compile(r"(?<![\w$])\$([a-z][a-z0-9-]{2,}(?::[a-z0-9-]+)?)\b")
SKILL_MD_RE = re.compile(r"skills/+(" + NAME + r")/+SKILL\.md")
# Wrappers the harnesses add around real user text.
NOT_USER = ("<environment_context", "<user_instructions", "# AGENTS.md", "<system-reminder", "<local-command",
            "<task-notification", "<turn_aborted", "Caveat:", "This session is being continued")
UTC = dt.timezone.utc


def parse_ts(s):
    if not isinstance(s, str):
        return None
    try:
        t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def iter_records(path: Path):
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue  # an active log can end mid-line
            if isinstance(r, dict):
                yield r


class Tally:
    def __init__(self, known: set[str]):
        self.known = known
        self.invocations: Counter = Counter()
        self.by_source: dict[str, Counter] = {}
        self.sessions: dict[str, set] = {}
        self.phrases: Counter = Counter()
        self.user_messages: Counter = Counter()
        self.session_count: Counter = Counter()
        self.turn: Counter = Counter()  # per session: real user messages so far
        self.seen_turn: set = set()

    def skill(self, name: str, how: str, session: str):
        if not isinstance(name, str) or not VALID_NAME.match(name):
            return
        self.by_source.setdefault(name, Counter())[how] += 1
        self.sessions.setdefault(name, set()).add(session)
        key = (session, self.turn[session], name)  # a mention and the read it triggers count once
        if key not in self.seen_turn:
            self.seen_turn.add(key)
            self.invocations[name] += 1

    def user_message(self, texts: list[str], harness: str, session: str):
        t = "\n".join(x.strip() for x in texts if isinstance(x, str)).strip()
        real = bool(t) and not t.startswith(NOT_USER)
        if real:
            self.turn[session] += 1  # before recording this message's own signals
            self.user_messages[harness] += 1
        for m in SLASH_RE.finditer(t):
            self.skill(m.group(1), "slash", session)
        if not real:
            return
        for m in DOLLAR_RE.finditer(t):
            self.skill(m.group(1), "dollar", session)
        for k, rx in PHRASE_RE.items():
            if rx.search(t):
                self.phrases[k] += 1

    def real_skills(self) -> list[str]:
        """Names invoked through the Skill tool or a SKILL.md read, or installed. Drops built-in slash
        commands and shell variables that only look like `/name` or `$name`."""
        return sorted(n for n in self.invocations
                      if n in self.known or self.by_source[n].keys() & {"tool", "read"})

    def together(self, names: list[str]) -> dict[str, int]:
        """Pairs of skills used in the same session, in at least two sessions."""
        per_session: dict[str, set] = {}
        for n in names:
            for s in self.sessions[n]:
                per_session.setdefault(s, set()).add(n)
        pairs = Counter(p for used in per_session.values() for p in itertools.combinations(sorted(used), 2))
        return {f"{a} + {b}": c for (a, b), c in sorted(pairs.items()) if c >= 2}


def in_window(ts, since, until):
    return ts is not None and since <= ts < until


def modified_since(path: Path, since) -> bool:
    return dt.datetime.fromtimestamp(path.stat().st_mtime, UTC) >= since


def scan_claude(root: Path, since, until, tally: Tally):
    if not root.is_dir():
        return
    for path in root.rglob("*.jsonl"):
        if "subagents" in path.parts or not modified_since(path, since):
            continue
        session = f"claude:{path.stem}"
        seen = False
        for r in iter_records(path):
            if not in_window(parse_ts(r.get("timestamp")), since, until):
                continue
            seen = True
            msg = r.get("message") if isinstance(r.get("message"), dict) else {}
            content = msg.get("content")
            if r.get("type") == "user" and not r.get("isMeta"):
                if isinstance(content, str):
                    tally.user_message([content], "claude", session)
                elif isinstance(content, list):
                    texts = [b.get("text") for b in content if isinstance(b, dict) and b.get("type") == "text"]
                    if texts:
                        tally.user_message(texts, "claude", session)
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
        if not modified_since(path, since):
            continue
        session = f"codex:{path.stem}"
        seen = False
        for r in iter_records(path):
            if not in_window(parse_ts(r.get("timestamp")), since, until):
                continue
            seen = True
            p = r.get("payload") if isinstance(r.get("payload"), dict) else {}
            if r.get("type") != "response_item":
                continue
            if p.get("type") == "message" and p.get("role") == "user":
                texts = [c.get("text") for c in p.get("content") or []
                         if isinstance(c, dict) and c.get("type") == "input_text"]
                if texts:
                    tally.user_message(texts, "codex", session)
            elif p.get("type") in ("function_call", "custom_tool_call"):
                args = p.get("arguments") or p.get("input") or ""
                text = args if isinstance(args, str) else json.dumps(args)
                text = text.replace("\\\\", "/").replace("\\", "/")  # Windows paths, JSON-escaped or not
                for name in set(SKILL_MD_RE.findall(text)):
                    tally.skill(name, "read", session)
        if seen:
            tally.session_count["codex"] += 1


def installed_skills() -> set[str]:
    names = set()
    for d in (Path.home() / ".agents" / "skills", Path.home() / ".claude" / "skills"):
        if d.is_dir():
            names.update(p.name for p in d.iterdir() if VALID_NAME.match(p.name) and (p / "SKILL.md").exists())
    return names


MACHINE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,62}$")
SNAPSHOT_FILE = re.compile(r"^(\d{4}-\d{2}-\d{2})-([A-Za-z0-9][A-Za-z0-9-]{0,62})\.json$")


def read_snapshot(path: Path):
    """The snapshot in `path` if it is exactly what this script writes (names and counts only), else None."""
    m = SNAPSHOT_FILE.match(path.name)
    if not m:
        return None
    def no_duplicates(pairs):
        if len({k for k, _ in pairs}) != len(pairs):
            raise ValueError("duplicate key")
        return dict(pairs)
    try:
        d = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=no_duplicates)
        last = dt.date.fromisoformat(m.group(1))
        if not (dt.date.fromisoformat(d["since"]) < dt.date.fromisoformat(d["until"]) == last + dt.timedelta(days=1)):
            return None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None

    def counts(x, keys=None):
        return isinstance(x, dict) and all(isinstance(v, int) and not isinstance(v, bool) for v in x.values()) \
            and all((k in keys) if keys else VALID_NAME.match(k) for k in x)

    ok = (isinstance(d, dict)
          and set(d) == {"schema", "machine", "since", "until", "timezone", "sessions", "user_messages", "skills",
                         "used_together", "unused_installed", "phrases", "phrase_patterns"}
          and d["schema"] == 1 and d["machine"] == m.group(2) and d["timezone"] == "UTC"
          and counts(d["sessions"], {"claude", "codex"}) and counts(d["user_messages"], {"claude", "codex"})
          and isinstance(d["skills"], dict)
          and all(VALID_NAME.match(k) and isinstance(v, dict) and set(v) == {"invocations", "sessions", "by"}
                  and isinstance(v["invocations"], int) and isinstance(v["sessions"], int)
                  and counts(v["by"], {"tool", "slash", "dollar", "read"}) for k, v in d["skills"].items())
          and isinstance(d["used_together"], dict)
          and all(isinstance(v, int) and len(k.split(" + ")) == 2 and all(VALID_NAME.match(n) for n in k.split(" + "))
                  for k, v in d["used_together"].items())
          and isinstance(d["unused_installed"], list)
          and all(isinstance(n, str) and VALID_NAME.match(n) for n in d["unused_installed"])
          and counts(d["phrases"], set(PHRASES)) and d["phrase_patterns"] == PHRASES)
    return d if ok else None


def snapshots(out: Path, machine: str) -> list[tuple[dt.date, Path]]:
    """This machine's valid snapshots by last day. Anything else in the folder is ignored."""
    found = []
    for p in out.glob(f"*-{machine}.json"):
        d = read_snapshot(p)
        if d and d["machine"] == machine:
            found.append((dt.date.fromisoformat(p.name[:10]), p))
    return sorted(found)


def write_atomic(path: Path, text: str):
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def snapshot(a, out: Path) -> int:
    today = dt.datetime.now(UTC).date()
    until_d = dt.date.fromisoformat(a.until) if a.until else today
    last_day = until_d - dt.timedelta(days=1)
    mine = snapshots(out, a.machine)
    if a.if_due is not None and mine and (last_day - mine[-1][0]).days < a.if_due:
        print(f"not due: last snapshot {mine[-1][1]}")
        return 0
    earlier = [s for s in mine if s[0] < last_day]
    if a.since:
        since_d = dt.date.fromisoformat(a.since)
    elif earlier:
        since_d = dt.date.fromisoformat(json.loads(earlier[-1][1].read_text(encoding="utf-8"))["until"])
    else:
        since_d = until_d - dt.timedelta(days=14)
    if since_d >= until_d:
        print(f"empty window {since_d}..{until_d}; nothing to do")
        return 0
    since = dt.datetime.combine(since_d, dt.time(), UTC)
    until = dt.datetime.combine(until_d, dt.time(), UTC)

    known = installed_skills()
    tally = Tally(known)
    claude_home = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")).expanduser()
    codex_home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()
    scan_claude(claude_home / "projects", since, until, tally)
    scan_codex(codex_home / "sessions", since, until, tally)

    names = tally.real_skills()
    snap = {
        "schema": 1,
        "machine": a.machine,
        "since": since_d.isoformat(),
        "until": until_d.isoformat(),
        "timezone": "UTC",
        "sessions": dict(tally.session_count),
        "user_messages": dict(tally.user_messages),
        "skills": {n: {"invocations": tally.invocations[n], "sessions": len(tally.sessions[n]),
                       "by": dict(tally.by_source[n])} for n in names},
        "used_together": tally.together(names),
        "unused_installed": sorted(s for s in known if s not in tally.invocations),
        "phrases": dict(sorted(tally.phrases.items())),
        "phrase_patterns": PHRASES,
    }
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{last_day.isoformat()}-{a.machine}.json"
    write_atomic(path, json.dumps(snap, indent=2) + "\n")
    print(path)
    return 0


def git(repo: Path, *args, check=False):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {args[0]}: {(r.stderr or r.stdout).strip()}")
    return r


def gh(*args):
    """gh against github.com, where the metrics repo is cloned from, whatever GH_HOST says."""
    return subprocess.run(["gh", *args], capture_output=True, text=True, env={**os.environ, "GH_HOST": "github.com"})


def metrics_repo() -> str | None:
    """SKILLS_METRICS_REPO if set, else agent-metrics under the GitHub user gh is signed in to."""
    repo = os.environ.get("SKILLS_METRICS_REPO", "").strip()
    if repo:
        return repo
    if not shutil.which("gh"):
        return None
    r = gh("api", "user", "--jq", ".login")
    login = r.stdout.strip()
    if r.returncode != 0 or not re.fullmatch(r"[A-Za-z0-9-]+", login):
        print("not published: could not read the signed-in GitHub user (gh auth status)", file=sys.stderr)
        return None
    return f"{login}/agent-metrics"


def private_repo(repo: str) -> bool:
    if not shutil.which("gh"):
        print("not published: gh is required to confirm the metrics repo is private", file=sys.stderr)
        return False
    r = gh("repo", "view", repo, "--json", "nameWithOwner,visibility", "--jq", '"\\(.nameWithOwner) \\(.visibility)"')
    if r.returncode != 0 or r.stdout.split()[1:] != ["PRIVATE"]:
        print(f"not published: {repo} is not a private repo you can access", file=sys.stderr)
        return False
    # A renamed or transferred repo redirects; publish only to the repo that was asked for.
    if r.stdout.split()[0].lower() != repo.lower():
        print(f"not published: {repo} now redirects to {r.stdout.split()[0]}", file=sys.stderr)
        return False
    return True


def verify_clone(out: Path, repo: str, url_re) -> bool:
    """`out` is its own repository root and every fetch and push URL of origin is `repo` on GitHub."""
    top = git(out, "rev-parse", "--show-toplevel")
    fetch = git(out, "remote", "get-url", "--all", "origin")
    push = git(out, "remote", "get-url", "--push", "--all", "origin")
    ok = (all(r.returncode == 0 for r in (top, fetch, push))
          and Path(top.stdout.strip()).resolve() == out.resolve()
          and fetch.stdout.split() and push.stdout.split()
          and all(url_re.match(u) for u in fetch.stdout.split() + push.stdout.split()))
    if not ok:
        print(f"not published: {out} is not a clone of {repo}", file=sys.stderr)
    return bool(ok)


def ensure_clone(out: Path, repo: str) -> bool:
    """Make `out` the clone of `repo` (its own root, origin = repo), keeping snapshots already there."""
    url_re = re.compile(r"^(https://github\.com/|git@github\.com:|ssh://git@github\.com/)" + re.escape(repo)
                        + r"(\.git)?/?$", re.I)
    if (out / ".git").exists():
        return verify_clone(out, repo, url_re)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".metrics-clone-", dir=out.parent))
    done = False
    try:
        r = subprocess.run(["git", "clone", "-q", f"https://github.com/{repo}", str(tmp / "repo")],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(f"not published: could not clone {repo}", file=sys.stderr)
            return False
        local = list(out.iterdir()) if out.exists() else []
        clash = [f.name for f in local if (tmp / "repo" / f.name).exists()]
        if clash:
            print(f"not published: {', '.join(clash)} exist in both {out} and the repo", file=sys.stderr)
            return False
        for f in local:  # copy first; the originals stay until the clone is in place
            (shutil.copytree if f.is_dir() else shutil.copy2)(str(f), str(tmp / "repo" / f.name))
        if out.exists():
            out.rename(tmp / "before")
        try:
            (tmp / "repo").rename(out)
        except OSError:
            if (tmp / "before").exists():
                (tmp / "before").rename(out)  # put the original back
            raise
        done = True
        return verify_clone(out, repo, url_re)
    finally:
        # Keep the temporary folder whenever it may hold the only copy of the original files.
        if done or not (tmp / "before").exists():
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            print(f"kept {tmp} for recovery", file=sys.stderr)


def rebase_in_progress(out: Path) -> bool:
    return any((out / git(out, "rev-parse", "--git-path", s).stdout.strip()).exists()
               for s in ("rebase-merge", "rebase-apply"))


def prepare(out: Path, repo: str) -> bool:
    """Verified clone, up to date, so this machine's earlier snapshots set the window."""
    if not private_repo(repo) or not ensure_clone(out, repo):
        return False
    if rebase_in_progress(out):
        print("not published: a rebase is in progress in the clone; finish or abort it", file=sys.stderr)
        return False
    if git(out, "pull", "-q", "--rebase", "origin").returncode != 0:
        if rebase_in_progress(out):
            git(out, "rebase", "--abort")  # the one this pull started
        print("could not update the clone; using the local snapshots", file=sys.stderr)
    return True


def publish(out: Path, repo: str) -> int:
    try:
        if rebase_in_progress(out):
            raise RuntimeError("a rebase is in progress in the clone; finish or abort it")
        if git(out, "symbolic-ref", "-q", "HEAD").returncode != 0:
            raise RuntimeError("HEAD is detached; check out the default branch")
        if git(out, "diff", "--cached", "--quiet").returncode != 0:
            raise RuntimeError("the clone has staged changes this script did not make")
        pending = []
        for p in sorted(out.glob("*.json")):
            d = read_snapshot(p)
            if d:  # publish the validated data, not whatever bytes the file holds
                write_atomic(p, json.dumps(d, indent=2) + "\n")
                pending.append(p.name)
        if pending:
            git(out, "add", "--", *pending, check=True)
        new = git(out, "diff", "--cached", "--name-only").stdout.split()
        if new and git(out, "commit", "-q", "-m", "snapshot: " + ", ".join(new), "--", *new).returncode != 0:
            git(out, "reset", "-q", "--", *new)  # unstage our own files so the next run can retry
            raise RuntimeError("git commit failed; snapshots kept for the next run")
        for attempt in range(3):
            if git(out, "pull", "-q", "--rebase", "origin").returncode != 0:
                git(out, "rebase", "--abort")
                raise RuntimeError("pull --rebase failed; local commits kept for the next run")
            if git(out, "push", "-q", "origin", "HEAD").returncode == 0:
                print(f"published to {repo}")
                return 0
        raise RuntimeError("push rejected three times; local commits kept for the next run")
    except RuntimeError as e:
        print(f"publish failed: {e}", file=sys.stderr)
        return 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--out", default=str(Path.home() / ".agents" / "metrics"))
    ap.add_argument("--machine",
                    default=re.sub(r"[^A-Za-z0-9-]", "-", platform.node().split(".")[0]).strip("-")[:63] or "machine")
    ap.add_argument("--if-due", type=int, metavar="DAYS")
    ap.add_argument("--publish", action="store_true")
    a = ap.parse_args()
    if not MACHINE.match(a.machine):
        ap.error("--machine: letters, digits and dashes only")
    out = Path(a.out).expanduser()
    repo = metrics_repo() if a.publish else None
    if a.publish and not repo and not shutil.which("gh"):
        print("not published: gh is required to find the metrics repo", file=sys.stderr)
    ready = bool(repo) and prepare(out, repo)
    rc = snapshot(a, out)
    # Publish even when no snapshot was due, so one that failed to publish earlier goes out now.
    if ready:
        rc = publish(out, repo) or rc
    elif a.publish:
        rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
