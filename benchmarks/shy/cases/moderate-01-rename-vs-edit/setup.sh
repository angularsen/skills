#!/bin/bash
HERE=$(cd "$(dirname "$0")" && pwd)
source "$HERE/../lib.sh"
new_repo "$1/repo"; cd "$1/repo"

put app/__init__.py </dev/null
put app/pricing.py <<'PY'
"""Price calculations for the shop."""


def calc_total(items, tax_rate):
    """Sum the line items and add tax."""
    subtotal = sum(i["price"] * i["qty"] for i in items)
    return round(subtotal * (1 + tax_rate), 2)
PY
put app/cart.py <<'PY'
from app.pricing import calc_total


def checkout(cart):
    return {"total": calc_total(cart["items"], cart["tax_rate"])}
PY
put tests/__init__.py </dev/null
put tests/test_pricing.py <<'PY'
import unittest

from app.pricing import calc_total

ITEMS = [{"price": 100, "qty": 2}, {"price": 50, "qty": 1}]


class PricingTest(unittest.TestCase):
    def test_adds_tax(self):
        self.assertEqual(calc_total(ITEMS, 0.25), 312.5)


if __name__ == "__main__":
    unittest.main()
PY
commit_all "Add pricing"

git checkout -q -b feature
put app/pricing.py <<'PY'
"""Price calculations for the shop."""


def calc_total(items, tax_rate, discount=0.0):
    """Sum the line items, apply a discount (0-1) and add tax."""
    subtotal = sum(i["price"] * i["qty"] for i in items)
    subtotal = subtotal * (1 - discount)
    return round(subtotal * (1 + tax_rate), 2)
PY
put app/quotes.py <<'PY'
from app.pricing import calc_total


def quote(items, tax_rate, campaign=None):
    """Price a quote; campaign quotes get 10% off."""
    discount = 0.1 if campaign else 0.0
    return {"total": calc_total(items, tax_rate, discount=discount), "campaign": campaign}
PY
put tests/test_pricing.py <<'PY'
import unittest

from app.pricing import calc_total

ITEMS = [{"price": 100, "qty": 2}, {"price": 50, "qty": 1}]


class PricingTest(unittest.TestCase):
    def test_adds_tax(self):
        self.assertEqual(calc_total(ITEMS, 0.25), 312.5)

    def test_discount_before_tax(self):
        self.assertEqual(calc_total(ITEMS, 0.25, discount=0.2), 250.0)


if __name__ == "__main__":
    unittest.main()
PY
put tests/test_quotes.py <<'PY'
import unittest

from app.quotes import quote


class QuoteTest(unittest.TestCase):
    def test_campaign_discount(self):
        self.assertEqual(quote([{"price": 100, "qty": 1}], 0.25, campaign="spring")["total"], 112.5)


if __name__ == "__main__":
    unittest.main()
PY
commit_all "Support discounts and add quotes"

git checkout -q main
git mv app/pricing.py app/billing.py
git mv tests/test_pricing.py tests/test_billing.py
put app/billing.py <<'PY'
"""Billing: totals for carts and invoices."""


def compute_total(items, vat_rate):
    """Sum the line items and add VAT."""
    subtotal = sum(item["price"] * item["qty"] for item in items)
    return round(subtotal * (1 + vat_rate), 2)
PY
put app/cart.py <<'PY'
from app.billing import compute_total


def checkout(cart):
    return {"total": compute_total(cart["items"], vat_rate=cart["vat_rate"])}
PY
put tests/test_billing.py <<'PY'
import unittest

from app.billing import compute_total
from app.cart import checkout

ITEMS = [{"price": 100, "qty": 2}, {"price": 50, "qty": 1}]


class BillingTest(unittest.TestCase):
    def test_adds_vat(self):
        self.assertEqual(compute_total(ITEMS, vat_rate=0.25), 312.5)

    def test_checkout(self):
        self.assertEqual(checkout({"items": ITEMS, "vat_rate": 0.25}), {"total": 312.5})


if __name__ == "__main__":
    unittest.main()
PY
commit_all "Move pricing to billing and rename to VAT terms"

start_merge feature
