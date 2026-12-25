#!/usr/bin/env python3
"""Experiment B, Amendment 1: list every (task, test) that fails in at least
one trial, with no model, arm, reward or count attached, plus the test's
cleaned source from the v1.1 verifier, so the labeller stays blind.

Usage: python3 -I exp_b_label_list.py DATA_DIR SNAPSHOT_DIR OUT_JSON
"""
import ast
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import assertion_classes_v2 as ac  # noqa: E402
from exp_b_ctrf import read_trials  # noqa: E402


def main(data, snap, out):
    pairs = set()
    for t in read_trials(data):
        for name, status in (t["tests"] or []):
            if status not in ("passed", "skipped"):
                pairs.add((t["task"], name))
    rows = []
    for task, test in sorted(pairs):
        vp = os.path.join(snap, "tasks", task, "verifier", "test_outputs.py")
        src = None
        if os.path.exists(vp):
            tree, _ = ac.clean(open(vp, encoding="utf-8", errors="replace").read())
            fns = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                   and n.name == test.split("::")[-1]]
            if fns:
                src = ast.unparse(fns[0])
        rows.append({"task": task, "test": test, "source": src})
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rows, fh, indent=1)
    print(f"{len(rows)} failing (task, test) pairs; {sum(r['source'] is None for r in rows)} without v1.1 source")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
