#!/usr/bin/env python3
"""Assertion classes, second version: run the patterns over executable test
code only, and at the level of individual test functions.

Changes from coverage_analysis.py (round-1 review, M4):
  - comments, docstrings, print() calls and assert messages are removed
    before matching (ast parse, transform, ast.unparse), so a pattern in a
    comment, a log line or an error message no longer counts;
  - the completeness pattern `empty` is narrowed to `.empty` (pandas), so
    `np.empty(...)` allocations no longer match;
  - each test function is classified separately, and helpers it calls in
    the same file are not followed (a conservative choice).

Reports per-verifier class counts on the cleaned code, the number of
verifiers with at most one test function, and the share of test functions
that contain a mechanical pattern. Writes classes_v2_<label>.json and a
hand-check sample (seeded) for every class.

Usage: python3 assertion_classes_v2.py SNAPSHOT_DIR RESULTS_DIR LABEL
"""
import ast
import json
import os
import random
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import coverage_analysis as cov  # noqa: E402

SIGNALS = {k: list(v) for k, v in cov.SIGNALS.items()}
SIGNALS["complete"] = [p if p != r"empty" else r"\.empty\b" for p in SIGNALS["complete"]]
CLASSES = ("path", "schema", "numfmt", "complete")


class Clean(ast.NodeTransformer):
    def _strip_doc(self, node):
        if (node.body and isinstance(node.body[0], ast.Expr)
                and isinstance(getattr(node.body[0], "value", None), ast.Constant)
                and isinstance(node.body[0].value.value, str)):
            node.body = node.body[1:] or [ast.Pass()]
        return node

    def visit_Module(self, node):
        self.generic_visit(node)
        return self._strip_doc(node)

    def visit_FunctionDef(self, node):
        self.generic_visit(node)
        return self._strip_doc(node)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        self.generic_visit(node)
        return self._strip_doc(node)

    def visit_Expr(self, node):
        call = node.value
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "print":
            return ast.Pass()
        return self.generic_visit(node)

    def visit_Assert(self, node):
        node.msg = None
        return self.generic_visit(node)


def clean(src):
    tree = ast.parse(src)
    tree = Clean().visit(tree)
    ast.fix_missing_locations(tree)
    return tree, ast.unparse(tree)


def classes_of(text):
    return {c for c in CLASSES if any(re.search(p, text) for p in SIGNALS[c])}


def first_hit(text, c):
    for line in text.splitlines():
        if any(re.search(p, line) for p in SIGNALS[c]):
            return line.strip()[:140]
    return None


def main(snap, res, label):
    tasks = os.path.join(snap, "tasks")
    per = []
    for name in sorted(os.listdir(tasks)):
        vp = os.path.join(tasks, name, "verifier", "test_outputs.py")
        if not os.path.exists(vp):
            continue
        src = open(vp, encoding="utf-8", errors="replace").read()
        tree, code = clean(src)
        tests = [n for n in ast.walk(tree)
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")]
        tclasses = [sorted(classes_of(ast.unparse(t))) for t in tests]
        per.append({"task": name, "classes": sorted(classes_of(code)),
                    "raw_classes": sorted(classes_of(src)),
                    "n_tests": len(tests),
                    "tests_with_mechanical": sum(1 for c in tclasses if c),
                    "tests_with_mechanical_excl_numfmt": sum(1 for c in tclasses if set(c) - {"numfmt"}),
                    "code": code})
    n = len(per)
    out = {"n_verifiers": n, "class_counts_clean": {}, "class_counts_raw": {}}
    for c in CLASSES:
        out["class_counts_clean"][c] = sum(c in p["classes"] for p in per)
        out["class_counts_raw"][c] = sum(c in p["raw_classes"] for p in per)
    out["any_mechanical_clean"] = sum(bool(p["classes"]) for p in per)
    out["any_mechanical_clean_excl_numfmt"] = sum(bool(set(p["classes"]) - {"numfmt"}) for p in per)
    out["verifiers_le1_test"] = sum(p["n_tests"] <= 1 for p in per)
    shares = [p["tests_with_mechanical_excl_numfmt"] / p["n_tests"] for p in per if p["n_tests"]]
    q = statistics.quantiles(shares, n=4)
    out["share_tests_mechanical_excl_numfmt"] = {"median": round(statistics.median(shares), 3),
                                                "q1": round(q[0], 3), "q3": round(q[2], 3)}
    out["total_tests"] = sum(p["n_tests"] for p in per)
    out["tests_with_mechanical_excl_numfmt"] = sum(p["tests_with_mechanical_excl_numfmt"] for p in per)
    rng = random.Random(20261225)
    sample = {}
    for c in CLASSES:
        hits = [p for p in per if c in p["classes"]]
        sample[c] = [{"task": p["task"], "line": first_hit(p["code"], c)}
                     for p in rng.sample(hits, min(8, len(hits)))]
    out["hand_check_sample"] = sample
    out["per_task"] = [{k: v for k, v in p.items() if k != "code"} for p in per]
    with open(os.path.join(res, f"classes_v2_{label}.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1)
    slim = {k: v for k, v in out.items() if k not in ("per_task",)}
    print(json.dumps(slim, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
