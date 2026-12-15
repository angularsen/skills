#!/usr/bin/env python3
"""Print the archived skills that are installed globally from this repo, one per line.

Usage: scripts/archived-skills.py

A skill counts as ours only if the skills.sh lockfile (~/.agents/.skill-lock.json)
records this repo as its source: angularsen/skills on GitHub, or this clone's path.
An installed skill with the same name from any other source is left alone.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK = os.path.expanduser("~/.agents/.skill-lock.json")


def ours(entry):
    source = entry.get("source", "")
    url = entry.get("sourceUrl", "")
    if source == "angularsen/skills" or "github.com/angularsen/skills" in url:
        return True
    return entry.get("sourceType") == "local" and os.path.realpath(source) == os.path.realpath(ROOT)


def main():
    archive = os.path.join(ROOT, "archive")
    archived = sorted(
        name for name in os.listdir(archive) if os.path.isfile(os.path.join(archive, name, "SKILL.md"))
    ) if os.path.isdir(archive) else []
    try:
        with open(LOCK, encoding="utf-8") as fh:
            installed = json.load(fh).get("skills", {})
    except (OSError, ValueError):
        installed = {}
    for name in archived:
        if name in installed and ours(installed[name]):
            print(name)


if __name__ == "__main__":
    main()
