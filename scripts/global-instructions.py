#!/usr/bin/env python3
"""Write global/AGENTS.md into the user-level instruction files of Claude Code and Codex.

Usage: scripts/global-instructions.py [install|uninstall|status]

The content goes between a start and an end marker line in ~/.claude/CLAUDE.md and
~/.codex/AGENTS.md (CLAUDE_CONFIG_DIR and CODEX_HOME are honoured). Only the lines from
the start marker through the end marker are replaced (plus, on uninstall, the blank line
install put after a block at the top of the file); the rest of the file stays as it was, so
machine-specific notes and blocks written by other tools live alongside it. Marker lines in
fenced code are ignored; indented code blocks are not recognised.
A file with a missing, repeated or out-of-order marker is left untouched and reported.
Writes are atomic. Rerun after changing global/AGENTS.md; bootstrap does this on update.
"""
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "global", "AGENTS.md")
START = "<!-- angularsen/skills:global:start (managed by scripts/bootstrap; edit global/AGENTS.md in angularsen/skills) -->"
END = "<!-- angularsen/skills:global:end -->"


class Ambiguous(Exception):
    pass


def targets():
    claude = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    codex = os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")
    paths = [os.path.join(claude, "CLAUDE.md"), os.path.join(codex, "AGENTS.md")]
    # A symlinked file is written through once, at its target.
    return list(dict.fromkeys(os.path.realpath(p) for p in paths))


def read(path):
    try:
        with open(path, encoding="utf-8", newline="") as fh:
            return fh.read()
    except FileNotFoundError:
        return ""


START_LINE = re.compile(r"<!-- angularsen/skills:global:start(?: \([^\n]*\))? -->")
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")


def find_block(text):
    """(start, end) character offsets of the managed block including its trailing newline, or None.

    Marker lines inside fenced code blocks (CommonMark: a fence closes on the same
    character, at least as long) are examples, not markers.
    """
    starts, ends, offset = [], [], 0
    fence = None
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        opener = FENCE.match(body)
        if fence:
            if opener and opener.group(1)[0] == fence[0] and len(opener.group(1)) >= len(fence) \
                    and not body[opener.end():].strip():
                fence = None
        elif opener and not (opener.group(1)[0] == "`" and "`" in body[opener.end():]):
            fence = opener.group(1)
        elif START_LINE.fullmatch(body.strip()):
            starts.append(offset)
        elif body.strip() == END:
            ends.append(offset + len(line))
        offset += len(line)
    if not starts and not ends:
        return None
    if len(starts) != 1 or len(ends) != 1 or ends[0] <= starts[0]:
        raise Ambiguous("%d start and %d end markers" % (len(starts), len(ends)))
    return starts[0], ends[0]


def write_atomic(path, text):
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".global-instructions-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        if os.path.exists(path):
            os.chmod(tmp, os.stat(path).st_mode & 0o777)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main():
    action = (sys.argv[1:] or ["install"])[0]
    if action not in ("install", "uninstall", "status"):
        sys.exit("usage: global-instructions.py [install|uninstall|status]")
    content = read(SOURCE).strip()
    if action == "install" and not content:
        sys.exit("global-instructions: %s is missing or empty" % SOURCE)
    block = "%s\n%s\n%s\n" % (START, content, END)
    failed = False
    for path in targets():
        current = read(path)
        try:
            span = find_block(current)
        except Ambiguous as err:
            print("%s: left untouched, markers are ambiguous (%s); fix them by hand" % (path, err), file=sys.stderr)
            failed = True
            continue
        if action == "status":
            print("%s: %s" % (path, "installed" if span else "not installed"))
            continue
        if action == "install":
            if span:
                text = current[: span[0]] + block + current[span[1]:]
            else:
                # New block goes first, separated from existing content by a blank line.
                text = block + ("\n" + current if current else "")
        else:
            if not span:
                print("%s: not installed" % path)
                continue
            after = current[span[1]:]
            # Drop the separator line install added, if it is still there.
            if span[0] == 0 and after.startswith("\n"):
                after = after[1:]
            text = current[: span[0]] + after
        if text == current:
            print("%s: unchanged" % path)
        else:
            write_atomic(path, text)
            print("%s: %s" % (path, "updated" if action == "install" else "removed"))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
