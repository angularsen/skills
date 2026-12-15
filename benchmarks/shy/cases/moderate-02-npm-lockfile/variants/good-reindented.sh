#!/bin/bash
# Same content, different JSON formatting: must pass.
python3 - <<'PY'
import json
for f in ("package.json", "package-lock.json"):
    d = json.load(open(f))
    open(f, "w").write(json.dumps(d, indent=4) + "\n")
PY
