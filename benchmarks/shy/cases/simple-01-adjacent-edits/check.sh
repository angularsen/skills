#!/bin/bash
set -euo pipefail
python3 -m unittest -q test_shipping
grep -q "def test_rejects_non_positive_weight" test_shipping.py
grep -q "def test_rounds_to_two_decimals" test_shipping.py
python3 -I - <<'PY'
import sys; sys.path.insert(0, ".")
from shipping import shipping_cost
assert shipping_cost(2) == 79, shipping_cost(2)
assert shipping_cost(1, express=True) == 103.5
assert shipping_cost(0.333) == round(59 + 3.33, 2), shipping_cost(0.333)
for bad in (0, -1):
    try:
        shipping_cost(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("accepted weight %s" % bad)
PY
