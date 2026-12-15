#!/usr/bin/env python3
"""Check that skills/agent-footer/scripts/agent-footer.py matches another copy.

Usage: scripts/check-footer-parity.py [other-copy]

The other copy defaults to $AGENT_FOOTER_UPSTREAM, else ~/dev/wiki/scripts/agent-footer.py.
Docstrings and comments may differ (this public copy has generic examples); the code
must not. Exits 0 when equal, 1 when the code differs, 2 when the other copy is missing.
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OURS = os.path.join(HERE, "..", "skills", "agent-footer", "scripts", "agent-footer.py")


def code(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if (
            isinstance(body, list)
            and body
            and isinstance(body[0], ast.Expr)
            and isinstance(getattr(body[0], "value", None), ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            node.body = body[1:] or [ast.Pass()]
    return ast.dump(tree)


def main():
    other = (sys.argv[1:] or [os.environ.get("AGENT_FOOTER_UPSTREAM", "")])[0] or os.path.expanduser(
        "~/dev/wiki/scripts/agent-footer.py"
    )
    if not os.path.isfile(other):
        print("parity: no other copy at %s; skipped" % other, file=sys.stderr)
        sys.exit(2)
    if code(OURS) != code(other):
        print("parity: agent-footer.py code differs from %s" % other, file=sys.stderr)
        sys.exit(1)
    print("parity: agent-footer.py matches %s" % other)


if __name__ == "__main__":
    main()
