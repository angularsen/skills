#!/bin/bash
set -euo pipefail
test -f src/args.js && test -f src/duration.js && test -f src/index.js
python3 - <<'PY'
import json
pkg = json.load(open("package.json"))
lock = json.load(open("package-lock.json"))
want = {
    "kleur": ("^4.1.5", "4.1.5", "sha512-o+NO+8WrRiQEE4/7nwRJhN1HWpVmJm511pBHUxPLtp0BUISzlBplORYSmTclCnJvQq2tKu/sgl3xVpkc7ZWuQQ=="),
    "mri": ("^1.2.0", "1.2.0", "sha512-tzzskb3bG8LvYGFF/mDTpq3jpI6Q9wc3LEmBaghu+DdCssd1FakN7Bc0hVNmEyGq1bq3RgfkCb3cmQLpNPOroA=="),
    "ms": ("^2.1.3", "2.1.3", "sha512-6FlzubTLZG3J2a/NVCAleEhjzq5oxgHyaCU9yYXvcLsvoVaHJq/s5xXI6/XXP6tz7R9xAOtHnSO/tXtF3WRTlA=="),
}
ranges = {name: rng for name, (rng, _, _) in want.items()}
assert pkg["dependencies"] == ranges, pkg["dependencies"]
assert lock["lockfileVersion"] == 3
assert lock["packages"][""]["dependencies"] == ranges, lock["packages"][""]
assert {k for k in lock["packages"] if k} == {f"node_modules/{n}" for n in want}, list(lock["packages"])
for name, (rng, ver, integrity) in want.items():
    entry = lock["packages"][f"node_modules/{name}"]
    assert entry["version"] == ver, entry
    assert entry["resolved"] == f"https://registry.npmjs.org/{name}/-/{name}-{ver}.tgz", entry
    assert entry["integrity"] == integrity, entry
assert lock["name"] == pkg["name"] and lock["version"] == pkg["version"]
PY
