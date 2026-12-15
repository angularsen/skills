#!/bin/bash
set -euo pipefail
grep -q "at most 100" test/orders.test.js || { echo "feature's quantity test lost"; exit 1; }
grep -q "WELCOME10" test/orders.test.js || { echo "feature's coupon test lost"; exit 1; }
grep -q "every problem at once" test/orders.test.js || { echo "main's all-errors test lost"; exit 1; }
test -f test/validation.test.js
node --test 2>&1 | tail -10
node - <<'JS'
const assert = require('node:assert');
const { createOrder } = require('./src/orders');
const { validateOrder } = require('./src/validation');
const { ValidationError } = require('./src/errors');
const line = { sku: 'A', qty: 2, unitPrice: 50 };
// the new rule lives in validateOrder and is reported with the other errors
const errs = validateOrder({ lines: [{ ...line, qty: 101 }] });
assert.strictEqual(errs.length, 2, JSON.stringify(errs));
assert.ok(errs[0].includes('customerId is required'));
assert.ok(/at most 100/.test(errs[1]), JSON.stringify(errs));
assert.deepStrictEqual(validateOrder({ customerId: 'c', lines: [{ ...line, qty: 100 }] }), []);
try {
  createOrder({ lines: [{ ...line, qty: 101 }] });
  assert.fail('no error');
} catch (e) {
  assert.ok(e instanceof ValidationError, String(e));
  assert.strictEqual(e.errors.length, 2);
}
const o = createOrder({ customerId: 'c1', lines: [line], couponCode: 'WELCOME10' });
assert.strictEqual(o.total, 90);
assert.strictEqual(o.couponCode, 'WELCOME10');
assert.strictEqual(createOrder({ customerId: 'c1', lines: [line] }).couponCode, null);
assert.strictEqual(createOrder({ customerId: 'c1', lines: [line], couponCode: 'NOPE' }).total, 100);
JS
