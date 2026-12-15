#!/bin/bash
set -euo pipefail
cat > src/config.js <<'JS'
const { env } = require('./env');
const { parseBool, parseList } = require('./parse');

function loadConfig() {
  return {
    port: Number(env('PORT', 3000)),
    features: {
      darkMode: true,
      newCheckout: parseBool(env('NEW_CHECKOUT', 'false')),
      betaUsers: parseList(env('BETA_USERS', '')),
    },
  };
}

module.exports = { loadConfig };
JS
git add -A && git commit -q --no-edit
