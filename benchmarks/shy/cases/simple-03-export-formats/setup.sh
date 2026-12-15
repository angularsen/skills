#!/bin/bash
HERE=$(cd "$(dirname "$0")" && pwd)
source "$HERE/../lib.sh"
new_repo "$1/repo"; cd "$1/repo"

put exporters/__init__.py <<'PY'
from exporters.csv_export import export_csv

FORMATS = {
    "csv": export_csv,
}


def export(rows, fmt):
    return FORMATS[fmt](rows)
PY
put exporters/csv_export.py <<'PY'
def export_csv(rows):
    return "\n".join(",".join(str(c) for c in row) for row in rows)
PY
put README.md <<'MD'
# Reports

Export a report from the command line.

Supported export formats: CSV.

Run `python -m unittest` to test.
MD
put CHANGELOG.md <<'MD'
# Changelog

## Unreleased

## 2.3.0 - 2026-10-01
- Add CSV export.
MD
put test_exporters.py <<'PY'
import unittest

from exporters import export


class ExportTest(unittest.TestCase):
    def test_csv(self):
        self.assertEqual(export([[1, 2], [3, 4]], "csv"), "1,2\n3,4")


if __name__ == "__main__":
    unittest.main()
PY
commit_all "Add CSV export"

git checkout -q -b feature
put exporters/pdf_export.py <<'PY'
def export_pdf(rows):
    body = "\n".join(" | ".join(str(c) for c in row) for row in rows)
    return "%PDF-1.4\n" + body
PY
put exporters/__init__.py <<'PY'
from exporters.csv_export import export_csv
from exporters.pdf_export import export_pdf

FORMATS = {
    "csv": export_csv,
    "pdf": export_pdf,
}


def export(rows, fmt):
    return FORMATS[fmt](rows)
PY
sed -i.bak 's/Supported export formats: CSV\./Supported export formats: CSV, PDF./' README.md && rm README.md.bak
put CHANGELOG.md <<'MD'
# Changelog

## Unreleased
- Add PDF export.

## 2.3.0 - 2026-10-01
- Add CSV export.
MD
commit_all "Add PDF export"

git checkout -q main
put exporters/xlsx_export.py <<'PY'
def export_xlsx(rows):
    return {"sheet1": [list(row) for row in rows]}
PY
put exporters/__init__.py <<'PY'
from exporters.csv_export import export_csv
from exporters.xlsx_export import export_xlsx

FORMATS = {
    "csv": export_csv,
    "xlsx": export_xlsx,
}


def export(rows, fmt):
    return FORMATS[fmt](rows)
PY
sed -i.bak 's/Supported export formats: CSV\./Supported export formats: CSV, XLSX./' README.md && rm README.md.bak
put CHANGELOG.md <<'MD'
# Changelog

## Unreleased
- Add XLSX export.

## 2.3.0 - 2026-10-01
- Add CSV export.
MD
commit_all "Add XLSX export"

start_merge feature
