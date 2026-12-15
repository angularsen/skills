#!/bin/bash
HERE=$(cd "$(dirname "$0")" && pwd)
source "$HERE/../lib.sh"
new_repo "$1/repo"; cd "$1/repo"

put package.json <<'JSON'
{
  "name": "shop-config",
  "version": "1.0.0",
  "private": true,
  "scripts": { "test": "node --test" }
}
JSON
put src/env.js <<'JS'
function env(name, fallback) {
  const value = process.env[name];
  return value === undefined ? fallback : value;
}

module.exports = { env };
JS
put src/parse.js <<'JS'
function parseBool(value) {
  return ['1', 'true', 'yes', 'on'].includes(String(value).trim().toLowerCase());
}

function parseList(value) {
  return String(value)
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
}

module.exports = { parseBool, parseList };
JS
put src/config.js <<'JS'
const { env } = require('./env');

function loadConfig() {
  return {
    port: Number(env('PORT', 3000)),
    features: {
      darkMode: true,
    },
  };
}

module.exports = { loadConfig };
JS
put test/config.test.js <<'JS'
const test = require('node:test');
const assert = require('node:assert');
const { loadConfig } = require('../src/config');

test('defaults', () => {
  const config = loadConfig();
  assert.strictEqual(config.port, 3000);
  assert.strictEqual(config.features.darkMode, true);
});
JS
commit_all "Add config loader"

git checkout -q -b feature
put src/config.js <<'JS'
const { env } = require('./env');
const { parseList } = require('./parse');

function loadConfig() {
  return {
    port: Number(env('PORT', 3000)),
    features: {
      darkMode: true,
      betaUsers: parseList(env('BETA_USERS', '')),
    },
  };
}

module.exports = { loadConfig };
JS
put test/beta-users.test.js <<'JS'
const test = require('node:test');
const assert = require('node:assert');
const { loadConfig } = require('../src/config');

test('beta users come from BETA_USERS', () => {
  process.env.BETA_USERS = 'ann@example.com, bo@example.com';
  try {
    assert.deepStrictEqual(loadConfig().features.betaUsers, ['ann@example.com', 'bo@example.com']);
  } finally {
    delete process.env.BETA_USERS;
  }
});
JS
commit_all "Add beta users flag"

git checkout -q main
put src/config.js <<'JS'
const { env } = require('./env');
const { parseBool } = require('./parse');

function loadConfig() {
  return {
    port: Number(env('PORT', 3000)),
    features: {
      darkMode: true,
      newCheckout: parseBool(env('NEW_CHECKOUT', 'false')),
    },
  };
}

module.exports = { loadConfig };
JS
put test/new-checkout.test.js <<'JS'
const test = require('node:test');
const assert = require('node:assert');
const { loadConfig } = require('../src/config');

test('new checkout is off by default and follows NEW_CHECKOUT', () => {
  assert.strictEqual(loadConfig().features.newCheckout, false);
  process.env.NEW_CHECKOUT = 'yes';
  try {
    assert.strictEqual(loadConfig().features.newCheckout, true);
  } finally {
    delete process.env.NEW_CHECKOUT;
  }
});
JS
commit_all "Add new checkout flag"

start_merge feature
