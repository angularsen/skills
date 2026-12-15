#!/bin/bash
set -euo pipefail
python3 -m unittest -q test_exporters
python3 - <<'PY'
import re, sys
sys.path.insert(0, ".")
from exporters import FORMATS, export
assert set(FORMATS) == {"csv", "xlsx", "pdf"}, FORMATS
assert export([[1, 2]], "pdf").startswith("%PDF")
assert export([[1, 2]], "xlsx") == {"sheet1": [[1, 2]]}
readme = open("README.md").read()
line = re.search(r"^Supported export formats: (.*)$", readme, re.M).group(1)
assert {f.strip(" .") for f in line.split(",")} == {"CSV", "XLSX", "PDF"}, line
log = open("CHANGELOG.md").read()
unreleased = log.split("## Unreleased", 1)[1].split("## 2.3.0", 1)[0]
assert "- Add XLSX export." in unreleased and "- Add PDF export." in unreleased, unreleased
assert log.rstrip().endswith("## 2.3.0 - 2026-10-01\n- Add CSV export."), log
assert log.count("## Unreleased") == 1
PY
