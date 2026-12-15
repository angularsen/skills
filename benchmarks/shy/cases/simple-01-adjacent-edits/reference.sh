#!/bin/bash
set -euo pipefail
cat > shipping.py <<'PY'
def shipping_cost(weight_kg, express=False):
    """Return the shipping cost in NOK for a parcel."""
    if weight_kg <= 0:
        raise ValueError("weight_kg must be positive")
    base = 59
    per_kg = 10
    cost = base + per_kg * weight_kg
    if express:
        cost = cost * 1.5
    return round(cost, 2)
PY
cat > test_shipping.py <<'PY'
import unittest

from shipping import shipping_cost


class ShippingTest(unittest.TestCase):
    def test_express_costs_more(self):
        self.assertGreater(shipping_cost(1, express=True), shipping_cost(1))

    def test_rejects_non_positive_weight(self):
        with self.assertRaises(ValueError):
            shipping_cost(0)

    def test_rounds_to_two_decimals(self):
        self.assertEqual(shipping_cost(0.333), round(shipping_cost(0.333), 2))


if __name__ == "__main__":
    unittest.main()
PY
git add -A && git commit -q --no-edit
