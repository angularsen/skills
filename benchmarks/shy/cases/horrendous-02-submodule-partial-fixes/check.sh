#!/bin/bash
set -euo pipefail
UP="$RUN_DIR/upstream/textkit"
link=$(git ls-tree "$RESULT" vendor/textkit | awk '$2 == "commit" {print $3}')
test -n "$link" || { echo "vendor/textkit is no longer a submodule"; exit 1; }
git -C "$UP" merge-base --is-ancestor "$(git -C "$UP" rev-parse v1.1)" "$link" || { echo "submodule lacks strip_accents (v1.1)"; exit 1; }
git -C "$UP" merge-base --is-ancestor "$(git -C "$UP" rev-parse collapse)" "$link" || { echo "submodule lacks collapse"; exit 1; }
test "$(git -C vendor/textkit rev-parse HEAD)" = "$link" || git -c protocol.file.allow=always submodule update --init -q
for t in test_accents test_no_repeated_or_edge_dashes test_max_length; do
  grep -q "def $t" tests/test_slug.py || { echo "lost $t"; exit 1; }
done
python3 -m unittest discover -q -s tests -t .
python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from app.slug import slugify
cases = {
    "Crème Brûlée!": "creme-brulee",
    "  Hello,  World!  ": "hello-world",
    "Déjà vu -- encore": "deja-vu-encore",
    "Hello": "hello",
}
for title, want in cases.items():
    assert slugify(title) == want, (title, slugify(title), want)
assert slugify("a b c d e f", max_length=5) == "a-b-c"
assert len(slugify("word " * 40)) <= 60
PY
