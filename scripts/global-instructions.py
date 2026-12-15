#!/usr/bin/env python3
"""Write global/AGENTS.md into the user-level instruction files of Claude Code and Codex.

Usage: scripts/global-instructions.py [install|uninstall|status]

The content goes between marker comments in ~/.claude/CLAUDE.md and ~/.codex/AGENTS.md
(CLAUDE_CONFIG_DIR and CODEX_HOME are honoured). Everything outside the markers stays,
so machine-specific notes and blocks written by other tools live alongside it.
Rerun after changing global/AGENTS.md; bootstrap does this on every update.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "global", "AGENTS.md")
START = "<!-- angularsen/skills:global:start (managed by scripts/bootstrap; edit global/AGENTS.md in angularsen/skills) -->"
END = "<!-- angularsen/skills:global:end -->"
BLOCK = re.compile(r"\n*<!-- angularsen/skills:global:start[^\n]*-->.*?<!-- angularsen/skills:global:end -->\n*", re.S)


def targets():
    claude = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    codex = os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")
    return [os.path.join(claude, "CLAUDE.md"), os.path.join(codex, "AGENTS.md")]


def read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except FileNotFoundError:
        return ""


def write(path, text):
    if os.path.islink(path):
        # A symlinked instruction file points somewhere shared; write through it once.
        path = os.path.realpath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def main():
    action = (sys.argv[1:] or ["install"])[0]
    content = read(SOURCE).strip()
    if action == "install" and not content:
        sys.exit("global-instructions: %s is missing or empty" % SOURCE)
    for path in dict.fromkeys(os.path.realpath(p) if os.path.islink(p) else p for p in targets()):
        current = read(path)
        rest = BLOCK.sub("\n\n", current).strip()
        if action == "status":
            state = "installed" if BLOCK.search(current) else "not installed"
            print("%s: %s" % (path, state))
            continue
        if action == "install":
            block = "%s\n%s\n%s" % (START, content, END)
            text = block + ("\n\n" + rest if rest else "") + "\n"
        elif action == "uninstall":
            text = rest + "\n" if rest else ""
        else:
            sys.exit("usage: global-instructions.py [install|uninstall|status]")
        if text != current:
            write(path, text)
            print("%s: %s" % (path, "updated" if action == "install" else "removed"))
        else:
            print("%s: unchanged" % path)


if __name__ == "__main__":
    main()
