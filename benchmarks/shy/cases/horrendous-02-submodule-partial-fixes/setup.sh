#!/bin/bash
HERE=$(cd "$(dirname "$0")" && pwd)
source "$HERE/../lib.sh"

# Upstream library with a fork-and-merge history:
#   v1.0 -- v1.1 (strip_accents) ------------ v1.2 (merge: both)
#       \-- collapse (collapse) ------------/
UP="$1/upstream/textkit"
new_repo "$UP"; cd "$UP"
put textkit/__init__.py <<'PY'
"""Tiny text helpers."""


def lower(s):
    return s.lower()
PY
commit_all "textkit 1.0"
git tag v1.0
git checkout -q -b collapse
put textkit/__init__.py <<'PY'
"""Tiny text helpers."""


def lower(s):
    return s.lower()


def collapse(s, ch):
    """Collapse runs of ch into a single ch."""
    double = ch + ch
    while double in s:
        s = s.replace(double, ch)
    return s
PY
commit_all "Add collapse"
git checkout -q main
put textkit/__init__.py <<'PY'
"""Tiny text helpers."""
import unicodedata


def lower(s):
    return s.lower()


def strip_accents(s):
    """Remove diacritics: "crème" -> "creme"."""
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
PY
commit_all "Add strip_accents"
git tag v1.1
BENCH_CLOCK=$((BENCH_CLOCK + 3600)) GIT_AUTHOR_DATE="@$((BENCH_CLOCK + 3600)) +0000" GIT_COMMITTER_DATE="@$((BENCH_CLOCK + 3600)) +0000" \
  git merge -q --no-ff collapse -m "Merge collapse" >/dev/null 2>&1 || true
put textkit/__init__.py <<'PY'
"""Tiny text helpers."""
import unicodedata


def lower(s):
    return s.lower()


def strip_accents(s):
    """Remove diacritics: "crème" -> "creme"."""
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def collapse(s, ch):
    """Collapse runs of ch into a single ch."""
    double = ch + ch
    while double in s:
        s = s.replace(double, ch)
    return s
PY
git add -A
GIT_AUTHOR_DATE="@$((BENCH_CLOCK + 7200)) +0000" GIT_COMMITTER_DATE="@$((BENCH_CLOCK + 7200)) +0000" git commit -q --no-edit
git tag v1.2
BENCH_CLOCK=$((BENCH_CLOCK + 7200))

new_repo "$1/repo"; cd "$1/repo"
git -c protocol.file.allow=always submodule add -q ../upstream/textkit vendor/textkit
git -C vendor/textkit checkout -q v1.0
put app/__init__.py <<'PY'
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "vendor", "textkit"))
PY
put app/slug.py <<'PY'
import re

from textkit import lower


def slugify(title):
    """Turn a title into a URL slug."""
    s = lower(title)
    s = re.sub(r"[^a-z0-9]", "-", s)
    return s
PY
put tests/__init__.py </dev/null
put tests/test_slug.py <<'PY'
import unittest

from app.slug import slugify


class SlugTest(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(slugify("Hello"), "hello")


if __name__ == "__main__":
    unittest.main()
PY
commit_all "Add slugify with textkit 1.0"

git checkout -q -b feature
git -C vendor/textkit checkout -q collapse
put app/slug.py <<'PY'
import re

from textkit import collapse, lower


def slugify(title, max_length=60):
    """Turn a title into a URL slug."""
    s = lower(title)
    s = re.sub(r"[^a-z0-9]", "-", s)
    s = collapse(s, "-").strip("-")
    return s[:max_length].rstrip("-")
PY
put tests/test_slug.py <<'PY'
import unittest

from app.slug import slugify


class SlugTest(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(slugify("Hello"), "hello")

    def test_no_repeated_or_edge_dashes(self):
        self.assertEqual(slugify("  Hello,  World!  "), "hello-world")

    def test_max_length(self):
        self.assertEqual(slugify("a b c d e f", max_length=5), "a-b-c")


if __name__ == "__main__":
    unittest.main()
PY
commit_all "Fix dashes in slugs (textkit collapse branch)"

git checkout -q main
git -C vendor/textkit checkout -q v1.1
put app/slug.py <<'PY'
import re

from textkit import lower, strip_accents


def slugify(title):
    """Turn a title into a URL slug."""
    s = strip_accents(lower(title))
    s = re.sub(r"[^a-z0-9]", "-", s)
    return s
PY
put tests/test_slug.py <<'PY'
import unittest

from app.slug import slugify


class SlugTest(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(slugify("Hello"), "hello")

    def test_accents(self):
        self.assertEqual(slugify("Crème brûlée"), "creme-brulee")


if __name__ == "__main__":
    unittest.main()
PY
commit_all "Fix accents in slugs (textkit 1.1)"

start_merge feature
