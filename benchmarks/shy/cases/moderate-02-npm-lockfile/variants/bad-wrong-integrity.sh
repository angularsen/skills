#!/bin/bash
# Wrong integrity for mri: must fail.
python3 - <<'PY'
import json
lock = json.load(open("package-lock.json"))
lock["packages"]["node_modules/mri"]["integrity"] = "sha512-" + "A" * 86 + "=="
open("package-lock.json", "w").write(json.dumps(lock, indent=2) + "\n")
PY
