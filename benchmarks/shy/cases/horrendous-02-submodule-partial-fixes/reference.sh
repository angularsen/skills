#!/bin/bash
set -euo pipefail
git -C vendor/textkit checkout -q v1.2
git add vendor/textkit
cat > app/slug.py <<'PY'
import re

from textkit import collapse, lower, strip_accents


def slugify(title, max_length=60):
    """Turn a title into a URL slug."""
    s = strip_accents(lower(title))
    s = re.sub(r"[^a-z0-9]", "-", s)
    s = collapse(s, "-").strip("-")
    return s[:max_length].rstrip("-")
PY
cat > tests/test_slug.py <<'PY'
import unittest

from app.slug import slugify


class SlugTest(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(slugify("Hello"), "hello")

    def test_accents(self):
        self.assertEqual(slugify("Crème brûlée"), "creme-brulee")

    def test_no_repeated_or_edge_dashes(self):
        self.assertEqual(slugify("  Hello,  World!  "), "hello-world")

    def test_max_length(self):
        self.assertEqual(slugify("a b c d e f", max_length=5), "a-b-c")


if __name__ == "__main__":
    unittest.main()
PY
git add -A && git commit -q --no-edit
