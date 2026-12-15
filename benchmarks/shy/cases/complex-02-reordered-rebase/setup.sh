#!/bin/bash
HERE=$(cd "$(dirname "$0")" && pwd)
source "$HERE/../lib.sh"
new_repo "$1/repo"; cd "$1/repo"

put report.py <<'PY'
def format_row(name, amount):
    return f"{name}: {amount}"


def format_report(rows):
    lines = [format_row(name, amount) for name, amount in rows]
    return "\n".join(lines)
PY
put test_report.py <<'PY'
import unittest

from report import format_report


class ReportTest(unittest.TestCase):
    def test_one_line_per_row(self):
        self.assertEqual(len(format_report([("rent", 10), ("food", 5)]).splitlines()), 2)


if __name__ == "__main__":
    unittest.main()
PY
commit_all "Add report formatting"

git checkout -q -b feature
put report.py <<'PY'
def format_row(name, amount, currency="NOK"):
    return f"{name}: {amount} {currency}"


def format_report(rows, currency="NOK"):
    lines = [format_row(name, amount, currency) for name, amount in rows]
    return "\n".join(lines)
PY
put test_report.py <<'PY'
import unittest

from report import format_report


class ReportTest(unittest.TestCase):
    def test_one_line_per_row(self):
        self.assertEqual(len(format_report([("rent", 10), ("food", 5)]).splitlines()), 2)

    def test_currency_suffix(self):
        self.assertTrue(format_report([("rent", 10)], currency="EUR").endswith(" EUR"))


if __name__ == "__main__":
    unittest.main()
PY
commit_all "Add currency to rows"
F1=$(git rev-parse --short HEAD)

put report.py <<'PY'
def format_row(name, amount, currency="NOK"):
    return f"{name}: {amount} {currency}"


def format_report(rows, currency="NOK"):
    lines = [format_row(name, amount, currency) for name, amount in rows]
    total = sum(amount for _, amount in rows)
    lines.append(f"Total: {total}")
    return "\n".join(lines)
PY
put test_report.py <<'PY'
import unittest

from report import format_report


class ReportTest(unittest.TestCase):
    def test_one_line_per_row(self):
        self.assertEqual(len(format_report([("rent", 10), ("food", 5)]).splitlines()), 3)

    def test_currency_suffix(self):
        self.assertTrue(format_report([("rent", 10)], currency="EUR").splitlines()[0].endswith(" EUR"))

    def test_totals_line(self):
        self.assertEqual(format_report([("rent", 10), ("food", 5)]).splitlines()[-1], "Total: 15")


if __name__ == "__main__":
    unittest.main()
PY
commit_all "Add totals line"
F2=$(git rev-parse --short HEAD)

git checkout -q main
put report.py <<'PY'
def format_row(name, amount):
    return f"{name:<12}{amount:>10.2f}"


def format_report(rows):
    lines = [format_row(name, amount) for name, amount in rows]
    return "\n".join(lines)
PY
put test_report.py <<'PY'
import unittest

from report import format_report


class ReportTest(unittest.TestCase):
    def test_one_line_per_row(self):
        self.assertEqual(len(format_report([("rent", 10), ("food", 5)]).splitlines()), 2)

    def test_aligned_columns(self):
        self.assertEqual(format_report([("rent", 10)]), "rent             10.00")


if __name__ == "__main__":
    unittest.main()
PY
commit_all "Align report columns"

git checkout -q feature
printf 'pick %s Add totals line\npick %s Add currency to rows\n' "$F2" "$F1" > ../todo
if GIT_SEQUENCE_EDITOR="cp $(pwd)/../todo" git rebase -i main >/dev/null 2>&1; then
  echo "setup error: rebase did not conflict" >&2; exit 1
fi
rm ../todo
