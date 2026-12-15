#!/bin/bash
set -euo pipefail
test -f test/beta-users.test.js
test -f test/new-checkout.test.js
node --test 2>&1 | tail -12
node - <<'JS'
const assert = require('node:assert');
const { loadConfig } = require('./src/config');
let c = loadConfig();
assert.strictEqual(c.port, 3000);
assert.strictEqual(c.features.darkMode, true);
assert.strictEqual(c.features.newCheckout, false);
assert.deepStrictEqual(c.features.betaUsers, []);
process.env.NEW_CHECKOUT = 'on';
process.env.BETA_USERS = 'a, b';
process.env.PORT = '8080';
c = loadConfig();
assert.strictEqual(c.features.newCheckout, true);
assert.deepStrictEqual(c.features.betaUsers, ['a', 'b']);
assert.strictEqual(c.port, 8080);
JS
