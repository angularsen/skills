#!/bin/bash
set -euo pipefail
test -f src/args.js && test -f src/duration.js && test -f src/index.js
python3 - <<'PY'
import json
pkg = json.load(open("package.json"))
lock = json.load(open("package-lock.json"))
want = {"kleur": ("^4.1.5", "4.1.5"), "mri": ("^1.2.0", "1.2.0"), "ms": ("^2.1.3", "2.1.3")}
assert set(pkg["dependencies"]) == set(want), pkg["dependencies"]
assert lock["lockfileVersion"] == 3
assert set(lock["packages"][""]["dependencies"]) == set(want), lock["packages"][""]
for name, (rng, ver) in want.items():
    assert pkg["dependencies"][name] == rng
    entry = lock["packages"][f"node_modules/{name}"]
    assert entry["version"] == ver, entry
    assert entry["resolved"].endswith(f"/{name}-{ver}.tgz"), entry
    assert entry["integrity"].startswith("sha512-"), entry
assert lock["name"] == pkg["name"] and lock["version"] == pkg["version"]
PY
