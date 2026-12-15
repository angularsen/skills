#!/bin/bash
set -euo pipefail
test ! -e app/pricing.py || { echo "app/pricing.py was brought back"; exit 1; }
grep -rq "discount" tests/ || { echo "discount test lost"; exit 1; }
test -f tests/test_quotes.py
python3 -m unittest discover -q -s tests -t .
python3 - <<'PY'
import inspect, sys
sys.path.insert(0, ".")
from app.billing import compute_total
from app.cart import checkout
from app.quotes import quote
items = [{"price": 100, "qty": 2}, {"price": 50, "qty": 1}]
assert "vat_rate" in inspect.signature(compute_total).parameters
assert compute_total(items, vat_rate=0.25) == 312.5
assert compute_total(items, vat_rate=0.25, discount=0.2) == 250.0
assert checkout({"items": items, "vat_rate": 0.25}) == {"total": 312.5}
assert quote([{"price": 100, "qty": 1}], 0.25, campaign="x")["total"] == 112.5
assert quote([{"price": 100, "qty": 1}], 0.25)["total"] == 125.0
import app.quotes as q
src = inspect.getsource(q)
assert "app.billing" in src and "calc_total" not in src, src
PY
