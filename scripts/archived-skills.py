#!/usr/bin/env python3
"""Print the archived skills that are installed globally from this repo, one per line.

Usage: scripts/archived-skills.py

A skill counts as ours only if the skills.sh global lockfile (~/.agents/.skill-lock.json,
or $XDG_STATE_HOME/skills/.skill-lock.json) records this repo as its source: exactly
angularsen/skills on github.com, or this clone's path. A lockfile it cannot read is an error.
An installed skill with the same name from any other source is left alone.
"""
import json
import os
import sys
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "angularsen/skills"


def lock_path():
    """The global lockfile, where the skills CLI keeps it."""
    state = os.environ.get("XDG_STATE_HOME")
    if state:
        return os.path.join(state, "skills", ".skill-lock.json")
    return os.path.expanduser("~/.agents/.skill-lock.json")


def ours(entry):
    source = entry.get("source", "")
    if entry.get("sourceType") == "local":
        return os.path.realpath(source) == os.path.realpath(ROOT)
    url = urlparse(entry.get("sourceUrl", ""))
    path = url.path.strip("/")
    path = path[:-4] if path.endswith(".git") else path
    return source == REPO and url.hostname == "github.com" and path == REPO


def main():
    archive = os.path.join(ROOT, "archive")
    archived = sorted(
        name for name in os.listdir(archive) if os.path.isfile(os.path.join(archive, name, "SKILL.md"))
    ) if os.path.isdir(archive) else []
    lock = lock_path()
    if not os.path.exists(lock):
        return
    try:
        with open(lock, encoding="utf-8") as fh:
            installed = json.load(fh).get("skills", {})
    except (OSError, ValueError) as err:
        sys.exit("archived-skills: cannot read %s: %s" % (lock, err))
    for name in archived:
        if name in installed and ours(installed[name]):
            print(name)


if __name__ == "__main__":
    main()
