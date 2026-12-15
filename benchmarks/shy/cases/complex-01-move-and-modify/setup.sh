#!/bin/bash
HERE=$(cd "$(dirname "$0")" && pwd)
source "$HERE/../lib.sh"
new_repo "$1/repo"; cd "$1/repo"

put package.json <<'JSON'
{
  "name": "orders",
  "version": "2.0.0",
  "private": true,
  "scripts": { "test": "node --test" }
}
JSON
put src/orders.js <<'JS'
function createOrder(input) {
  if (!input.customerId) {
    throw new Error('customerId is required');
  }
  if (!Array.isArray(input.lines) || input.lines.length === 0) {
    throw new Error('order must have at least one line');
  }
  for (const line of input.lines) {
    if (line.qty <= 0) {
      throw new Error('qty must be positive');
    }
  }
  const total = input.lines.reduce((sum, l) => sum + l.qty * l.unitPrice, 0);
  return { customerId: input.customerId, lines: input.lines, total, status: 'new' };
}

module.exports = { createOrder };
JS
put test/orders.test.js <<'JS'
const test = require('node:test');
const assert = require('node:assert');
const { createOrder } = require('../src/orders');

const line = { sku: 'A', qty: 2, unitPrice: 50 };

test('creates an order with a total', () => {
  const order = createOrder({ customerId: 'c1', lines: [line] });
  assert.strictEqual(order.total, 100);
  assert.strictEqual(order.status, 'new');
});

test('requires a customer', () => {
  assert.throws(() => createOrder({ lines: [line] }), /customerId is required/);
});
JS
commit_all "Add order creation"

git checkout -q -b feature
put src/orders.js <<'JS'
const COUPONS = { WELCOME10: 0.1 };

function createOrder(input) {
  if (!input.customerId) {
    throw new Error('customerId is required');
  }
  if (!Array.isArray(input.lines) || input.lines.length === 0) {
    throw new Error('order must have at least one line');
  }
  for (const line of input.lines) {
    if (line.qty <= 0) {
      throw new Error('qty must be positive');
    }
    if (line.qty > 100) {
      throw new Error('qty must be at most 100');
    }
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
put test/orders.test.js <<'JS'
const test = require('node:test');
const assert = require('node:assert');
const { createOrder } = require('../src/orders');

const line = { sku: 'A', qty: 2, unitPrice: 50 };

test('creates an order with a total', () => {
  const order = createOrder({ customerId: 'c1', lines: [line] });
  assert.strictEqual(order.total, 100);
  assert.strictEqual(order.status, 'new');
});

test('requires a customer', () => {
  assert.throws(() => createOrder({ lines: [line] }), /customerId is required/);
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
commit_all "Cap line quantity and add coupons"

git checkout -q main
put src/errors.js <<'JS'
class ValidationError extends Error {
  constructor(errors) {
    super(errors.join('; '));
    this.name = 'ValidationError';
    this.errors = errors;
  }
}

module.exports = { ValidationError };
JS
put src/validation.js <<'JS'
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
      }
    });
  }
  return errors;
}

module.exports = { validateOrder };
JS
put src/orders.js <<'JS'
const { ValidationError } = require('./errors');
const { validateOrder } = require('./validation');

function createOrder(input) {
  const errors = validateOrder(input);
  if (errors.length > 0) {
    throw new ValidationError(errors);
  }
  const total = input.lines.reduce((sum, l) => sum + l.qty * l.unitPrice, 0);
  return { customerId: input.customerId, lines: input.lines, total, status: 'new' };
}

module.exports = { createOrder };
JS
put test/orders.test.js <<'JS'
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
JS
put test/validation.test.js <<'JS'
const test = require('node:test');
const assert = require('node:assert');
const { validateOrder } = require('../src/validation');

test('a valid order has no errors', () => {
  assert.deepStrictEqual(validateOrder({ customerId: 'c1', lines: [{ qty: 1, unitPrice: 1 }] }), []);
});
JS
commit_all "Extract order validation and report all errors"

start_merge feature
