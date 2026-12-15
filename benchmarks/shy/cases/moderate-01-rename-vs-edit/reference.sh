#!/bin/bash
set -euo pipefail
git rm -q --cached app/pricing.py tests/test_pricing.py 2>/dev/null || true
rm -f app/pricing.py tests/test_pricing.py
cat > app/billing.py <<'PY'
"""Billing: totals for carts and invoices."""


def compute_total(items, vat_rate, discount=0.0):
    """Sum the line items, apply a discount (0-1) and add VAT."""
    subtotal = sum(item["price"] * item["qty"] for item in items)
    subtotal = subtotal * (1 - discount)
    return round(subtotal * (1 + vat_rate), 2)
PY
cat > app/quotes.py <<'PY'
from app.billing import compute_total


def quote(items, vat_rate, campaign=None):
    """Price a quote; campaign quotes get 10% off."""
    discount = 0.1 if campaign else 0.0
    return {"total": compute_total(items, vat_rate, discount=discount), "campaign": campaign}
PY
cat > tests/test_billing.py <<'PY'
import unittest

from app.billing import compute_total
from app.cart import checkout

ITEMS = [{"price": 100, "qty": 2}, {"price": 50, "qty": 1}]


class BillingTest(unittest.TestCase):
    def test_adds_vat(self):
        self.assertEqual(compute_total(ITEMS, vat_rate=0.25), 312.5)

    def test_discount_before_vat(self):
        self.assertEqual(compute_total(ITEMS, vat_rate=0.25, discount=0.2), 250.0)

    def test_checkout(self):
        self.assertEqual(checkout({"items": ITEMS, "vat_rate": 0.25}), {"total": 312.5})


if __name__ == "__main__":
    unittest.main()
PY
git add -A && git commit -q --no-edit
