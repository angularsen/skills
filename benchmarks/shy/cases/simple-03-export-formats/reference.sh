#!/bin/bash
set -euo pipefail
cat > exporters/__init__.py <<'PY'
from exporters.csv_export import export_csv
from exporters.pdf_export import export_pdf
from exporters.xlsx_export import export_xlsx

FORMATS = {
    "csv": export_csv,
    "xlsx": export_xlsx,
    "pdf": export_pdf,
}


def export(rows, fmt):
    return FORMATS[fmt](rows)
PY
cat > README.md <<'MD'
# Reports

Export a report from the command line.

Supported export formats: CSV, XLSX, PDF.

Run `python -m unittest` to test.
MD
cat > CHANGELOG.md <<'MD'
# Changelog

## Unreleased
- Add XLSX export.
- Add PDF export.

## 2.3.0 - 2026-10-01
- Add CSV export.
MD
git add -A && git commit -q --no-edit
