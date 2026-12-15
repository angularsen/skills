#!/bin/bash
set -euo pipefail
main=$(git rev-parse main)
test "$(git rev-list --count "$main..$RESULT")" = 2 || { echo "expected exactly two commits on top of main"; exit 1; }
test "$(git rev-parse "$RESULT~2")" = "$main" || { echo "branch is not rebased onto main"; exit 1; }
test "$(git log -1 --format=%s "$RESULT~1")" = "Add totals line" || { echo "first replayed commit is not 'Add totals line'"; exit 1; }
test "$(git log -1 --format=%s "$RESULT")" = "Add currency to rows" || { echo "last commit is not 'Add currency to rows'"; exit 1; }
if git show "$RESULT~1:report.py" | grep -qi currency; then echo "'Add totals line' carries the currency change"; exit 1; fi
git show "$RESULT~1:report.py" | grep -q "Total:" || { echo "'Add totals line' lost the totals"; exit 1; }
git show "$RESULT~1" -- report.py | grep -q '^[-+].*currency' && { echo "'Add totals line' diff touches currency"; exit 1; }
git show "$RESULT" -- report.py | grep -q '^+.*currency' || { echo "'Add currency to rows' lost its change"; exit 1; }
grep -q "def test_currency_suffix" test_report.py && grep -q "def test_totals_line" test_report.py && grep -q "def test_aligned_columns" test_report.py
python3 -m unittest -q test_report
# the intermediate commit must work on its own
tmp=$(mktemp -d)
git archive "$RESULT~1" | tar -x -C "$tmp"
(cd "$tmp" && python3 -m unittest -q test_report)
rm -rf "$tmp"
python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from report import format_report, format_row
assert format_row("rent", 10) == "rent             10.00 NOK", repr(format_row("rent", 10))
assert format_row("rent", 10, "EUR").endswith(" EUR")
out = format_report([("rent", 10), ("food", 5)], currency="EUR").splitlines()
assert out[-1].startswith("Total: 15"), out
assert out[0].endswith("EUR") and len(out) == 3, out
PY
