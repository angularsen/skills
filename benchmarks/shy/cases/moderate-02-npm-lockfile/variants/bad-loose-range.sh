#!/bin/bash
# A looser root range than either side declared: must fail.
python3 - <<'PY'
import json
for f, path in (("package.json", ["dependencies"]), ("package-lock.json", ["packages", "", "dependencies"])):
    d = json.load(open(f))
    node = d
    for k in path:
        node = node[k]
    node["mri"] = "*"
    open(f, "w").write(json.dumps(d, indent=2) + "\n")
PY
