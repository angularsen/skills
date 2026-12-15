#!/bin/bash
HERE=$(cd "$(dirname "$0")" && pwd)
source "$HERE/../lib.sh"
new_repo "$1/repo"; cd "$1/repo"

KLEUR='"node_modules/kleur": {
      "version": "4.1.5",
      "resolved": "https://registry.npmjs.org/kleur/-/kleur-4.1.5.tgz",
      "integrity": "sha512-o+NO+8WrRiQEE4/7nwRJhN1HWpVmJm511pBHUxPLtp0BUISzlBplORYSmTclCnJvQq2tKu/sgl3xVpkc7ZWuQQ==",
      "license": "MIT",
      "engines": {
        "node": ">=6"
      }
    }'
MRI='"node_modules/mri": {
      "version": "1.2.0",
      "resolved": "https://registry.npmjs.org/mri/-/mri-1.2.0.tgz",
      "integrity": "sha512-tzzskb3bG8LvYGFF/mDTpq3jpI6Q9wc3LEmBaghu+DdCssd1FakN7Bc0hVNmEyGq1bq3RgfkCb3cmQLpNPOroA==",
      "license": "MIT",
      "engines": {
        "node": ">=4"
      }
    }'
MS='"node_modules/ms": {
      "version": "2.1.3",
      "resolved": "https://registry.npmjs.org/ms/-/ms-2.1.3.tgz",
      "integrity": "sha512-6FlzubTLZG3J2a/NVCAleEhjzq5oxgHyaCU9yYXvcLsvoVaHJq/s5xXI6/XXP6tz7R9xAOtHnSO/tXtF3WRTlA==",
      "license": "MIT"
    }'

# write_pkg <deps-json-lines> ; write_lock <root-deps-lines> <package-entries>
write_pkg() {
  printf '{\n  "name": "timer-cli",\n  "version": "1.4.0",\n  "private": true,\n  "main": "src/index.js",\n  "dependencies": {\n%s\n  }\n}\n' "$1" > package.json
}
write_lock() {
  printf '{\n  "name": "timer-cli",\n  "version": "1.4.0",\n  "lockfileVersion": 3,\n  "requires": true,\n  "packages": {\n    "": {\n      "name": "timer-cli",\n      "version": "1.4.0",\n      "dependencies": {\n%s\n      }\n    },\n    %s\n  }\n}\n' "$1" "$2" > package-lock.json
}

write_pkg '    "kleur": "^4.1.5"'
write_lock '        "kleur": "^4.1.5"' "$KLEUR"
put src/index.js <<'JS'
const kleur = require('kleur');

function main(argv) {
  console.log(kleur.green(`timer ${argv.join(' ')}`));
}

module.exports = { main };
JS
commit_all "Add timer cli"

git checkout -q -b feature
write_pkg '    "kleur": "^4.1.5",
    "mri": "^1.2.0"'
write_lock '        "kleur": "^4.1.5",
        "mri": "^1.2.0"' "$KLEUR,
    $MRI"
put src/args.js <<'JS'
const mri = require('mri');

function parseArgs(argv) {
  return mri(argv, { boolean: ['quiet'], alias: { q: 'quiet' } });
}

module.exports = { parseArgs };
JS
commit_all "Parse arguments with mri"

git checkout -q main
write_pkg '    "kleur": "^4.1.5",
    "ms": "^2.1.3"'
write_lock '        "kleur": "^4.1.5",
        "ms": "^2.1.3"' "$KLEUR,
    $MS"
put src/duration.js <<'JS'
const ms = require('ms');

function parseDuration(text) {
  const value = ms(text);
  if (value === undefined) throw new Error(`bad duration: ${text}`);
  return value;
}

module.exports = { parseDuration };
JS
commit_all "Parse durations with ms"

start_merge feature
