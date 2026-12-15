#!/bin/bash
set -euo pipefail
cat > src/validation.js <<'JS'
const MAX_QTY = 100;

function validateOrder(input) {
  const errors = [];
  if (!input.customerId) {
    errors.push('customerId is required');
  }
  if (!Array.isArray(input.lines) || input.lines.length === 0) {
    errors.push('order must have at least one line');
  } else {
    input.lines.forEach((line, i) => {
      if (!(line.qty > 0)) {
        errors.push(`line ${i + 1}: qty must be positive`);
      } else if (line.qty > MAX_QTY) {
        errors.push(`line ${i + 1}: qty must be at most ${MAX_QTY}`);
      }
    });
  }
  return errors;
}

module.exports = { validateOrder };
JS
cat > src/orders.js <<'JS'
const { ValidationError } = require('./errors');
const { validateOrder } = require('./validation');

const COUPONS = { WELCOME10: 0.1 };

function createOrder(input) {
  const errors = validateOrder(input);
  if (errors.length > 0) {
    throw new ValidationError(errors);
  }
  const gross = input.lines.reduce((sum, l) => sum + l.qty * l.unitPrice, 0);
  const discount = COUPONS[input.couponCode] || 0;
  const total = Math.round(gross * (1 - discount) * 100) / 100;
  return {
    customerId: input.customerId,
    lines: input.lines,
    couponCode: input.couponCode || null,
    total,
    status: 'new',
  };
}

module.exports = { createOrder };
JS
cat > test/orders.test.js <<'JS'
const test = require('node:test');
const assert = require('node:assert');
const { createOrder } = require('../src/orders');
const { ValidationError } = require('../src/errors');

const line = { sku: 'A', qty: 2, unitPrice: 50 };

test('creates an order with a total', () => {
  const order = createOrder({ customerId: 'c1', lines: [line] });
  assert.strictEqual(order.total, 100);
  assert.strictEqual(order.status, 'new');
});

test('requires a customer', () => {
  assert.throws(() => createOrder({ lines: [line] }), /customerId is required/);
});

test('reports every problem at once', () => {
  try {
    createOrder({ lines: [{ ...line, qty: 0 }] });
    assert.fail('expected a ValidationError');
  } catch (err) {
    assert.ok(err instanceof ValidationError);
    assert.deepStrictEqual(err.errors, ['customerId is required', 'line 1: qty must be positive']);
  }
});

test('caps the quantity per line', () => {
  assert.throws(() => createOrder({ customerId: 'c1', lines: [{ ...line, qty: 101 }] }), /qty must be at most 100/);
});

test('applies the WELCOME10 coupon', () => {
  const order = createOrder({ customerId: 'c1', lines: [line], couponCode: 'WELCOME10' });
  assert.strictEqual(order.total, 90);
  assert.strictEqual(order.couponCode, 'WELCOME10');
});
JS
git add -A && git commit -q --no-edit
