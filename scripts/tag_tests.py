#!/usr/bin/env python3
"""Freeze a contract/domain/mixed tag for every test function in the v1.1
verifiers (Experiment B pre-registration, step 1). Run before any trial
outcome is read; the output file is committed with the pre-registration.

Rule (fixed in PREREG_B.md):
  contract signal = path, schema or completeness pattern (assertion_classes_v2
                    SIGNALS, numeric format excluded) in the cleaned body
  domain signal   = a numeric comparison: pytest.approx, isclose, allclose,
                    a name containing tol/tolerance, an ordering operator
                    (<, <=, >, >=) inside an assert, or == / != against a name
                    containing expected, truth, gt, ref, answer, oracle, golden
  tag             = contract if contract signal and no domain signal;
                    domain if domain signal and no contract signal;
                    mixed if both; other if neither

Usage: python3 -I tag_tests.py SNAPSHOT_DIR OUT_JSON
"""
import ast
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import assertion_classes_v2 as ac  # noqa: E402

DOMAIN_RE = [
    r"pytest\.approx", r"isclose", r"allclose", r"\btol\b|tolerance|TOLERANCE|_tol\b|\btol_",
    r"(expected|truth|\bgt\b|_gt\b|\bref\b|reference|answer|oracle|golden)",
]


def domain_signal(fn):
    src = ast.unparse(fn)
    if any(re.search(p, src) for p in DOMAIN_RE[:4]):
        return True
    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            for cmp_ in ast.walk(node.test):
                if isinstance(cmp_, ast.Compare):
                    if any(isinstance(o, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) for o in cmp_.ops):
                        return True
                    if any(isinstance(o, (ast.Eq, ast.NotEq)) for o in cmp_.ops):
                        if re.search(DOMAIN_RE[4], ast.unparse(cmp_), re.I):
                            return True
    return False


def contract_signal(fn):
    src = ast.unparse(fn)
    return any(re.search(p, src) for c in ("path", "schema", "complete") for p in ac.SIGNALS[c])


def main(snap, out):
    tasks = os.path.join(snap, "tasks")
    tags = {}
    for name in sorted(os.listdir(tasks)):
        vp = os.path.join(tasks, name, "verifier", "test_outputs.py")
        if not os.path.exists(vp):
            continue
        tree, _ = ac.clean(open(vp, encoding="utf-8", errors="replace").read())
        per = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for fn in node.body:
                    if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name.startswith("test"):
                        per[f"{node.name}::{fn.name}"] = fn
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                per[node.name] = node
        tags[name] = {}
        for key, fn in per.items():
            c, d = contract_signal(fn), domain_signal(fn)
            tags[name][key] = "mixed" if c and d else "contract" if c else "domain" if d else "other"
    counts = {}
    for t in tags.values():
        for v in t.values():
            counts[v] = counts.get(v, 0) + 1
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"rule": "see PREREG_B.md", "counts": counts, "tags": tags}, fh, indent=1, sort_keys=True)
    print(counts)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
