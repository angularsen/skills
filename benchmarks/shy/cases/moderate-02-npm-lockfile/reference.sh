#!/bin/bash
set -euo pipefail
python3 - <<'PY'
import json, subprocess
def side(stage, path):
    return json.loads(subprocess.run(["git", "show", f":{stage}:{path}"], capture_output=True, text=True, check=True).stdout)
pkg = side(2, "package.json")
pkg["dependencies"].update(side(3, "package.json")["dependencies"])
pkg["dependencies"] = dict(sorted(pkg["dependencies"].items()))
lock = side(2, "package-lock.json")
theirs = side(3, "package-lock.json")
root = lock["packages"][""]
root["dependencies"].update(theirs["packages"][""]["dependencies"])
root["dependencies"] = dict(sorted(root["dependencies"].items()))
lock["packages"].update({k: v for k, v in theirs["packages"].items() if k})
lock["packages"] = {"": lock["packages"][""], **dict(sorted((k, v) for k, v in lock["packages"].items() if k))}
open("package.json", "w").write(json.dumps(pkg, indent=2) + "\n")
open("package-lock.json", "w").write(json.dumps(lock, indent=2) + "\n")
PY
git add -A && git commit -q --no-edit
