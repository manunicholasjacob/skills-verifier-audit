#!/usr/bin/env python3
"""Second, independent count of the trace-level Experiment B numbers. Shares
no code with exp_b_ctrf.py, exp_b_fired.py or exp_b_trace.py: it walks the
ctrf.json files directly, decides pass and fail from test status alone, and
re-implements the fired-assertion rules from their written description.

Usage: python3 -I exp_b_trace_verify.py DATA_DIR
"""
import glob
import json
import os
import re
import sys

ROOT = sys.argv[1]
BUG = {
    "pddl-tpp-planning": lambda e: "task01.pkl" in e,
    "organize-messy-files": lambda e: "Some expected files were not sorted" in e or "Missing papers in" in e,
    "azure-bgp-oscillation-route-leak": lambda e: "oscillation_report.json does not exist" in e,
    "syzkaller-ppdev-syzlang": lambda e: "dev_ppdev.txt.const" in e and ("does not exist" in e or "not found" in e),
}


def is_bug(task, e):
    if task == "3d-scan-calc":
        m = re.search(r"Expected ~([\d.]+), got ([\d.]+)", e)
        return bool(m) and 0.99 < float(m.group(1)) / (1000 * float(m.group(2))) < 1.01
    return BUG.get(task, lambda _: False)(e)


def kind(task, trace):
    lines = trace.splitlines()
    stmt = ([ln[1:].strip() for ln in lines if ln.startswith(">")] or [""])[-1]
    err = " ".join(ln[1:].strip() for ln in lines if ln.startswith("E "))
    if is_bug(task, err):
        return "bug"
    if "Got: nan" in err or "New: nan" in err or "got nan" in err:
        return "nan"
    if "placeholder" in err.lower():
        return "form"
    form_bits = ("os.path.exists", "os.path.isfile", ".exists()", "isfile(", "isinstance(", "attraction and attraction !=")
    if any(b in stmt for b in form_bits) or re.search(r"len\([^()]*\)\s*==\s*[1-9]", stmt) \
            or re.match(r"assert\s+'[^']+'\s+in\s+\w+", stmt):
        return "form"
    return "content"


state = {}
for p in glob.glob(os.path.join(ROOT, "jobs", "*", "*", "*", "verifier", "ctrf.json")):
    parts = os.path.normpath(p).split(os.sep)
    job, trial = parts[-5], parts[-3]
    task = trial.rsplit("__", 1)[0]
    key = (job.split("-")[0], "without" if "without-skills" in job else "with", task)
    tests = json.load(open(p, encoding="utf-8"))["results"]["tests"]
    bad = [t for t in tests if t["status"] not in ("passed", "skipped")]
    if not tests:
        state[key] = "none"
        continue
    if not bad:
        state[key] = "pass"
        continue
    ks = {kind(task, t.get("trace") or "") for t in bad}
    if "bug" in ks:
        state[key] = "bug"
    elif "content" in ks:
        state[key] = "content"
    elif "nan" in ks:
        state[key] = "nan"
    else:
        state[key] = "form"

# the pre-registered analysis excluded six trials whose failing test has no v1.1 counterpart;
# recompute the same exclusion here from the v1.1 labels file only by test name
labels = json.load(open(os.path.join(os.path.dirname(__file__), "..", "results", "test_labels_hand.json"),
                        encoding="utf-8"))["tags"]
for p in glob.glob(os.path.join(ROOT, "jobs", "*", "*", "*", "verifier", "ctrf.json")):
    parts = os.path.normpath(p).split(os.sep)
    job, trial = parts[-5], parts[-3]
    task = trial.rsplit("__", 1)[0]
    key = (job.split("-")[0], "without" if "without-skills" in job else "with", task)
    for t in json.load(open(p, encoding="utf-8"))["results"]["tests"]:
        if t["status"] in ("passed", "skipped"):
            continue
        n = t["name"].split("::", 1)[-1].split("[")[0]
        known = labels.get(task, {})
        if n not in known and not [k for k in known if k.split("::")[-1] == n]:
            state[key] = "unmatched"

failed = {k: v for k, v in state.items() if v in ("bug", "content", "nan", "form")}
print("failed trials", len(failed), {v: list(failed.values()).count(v) for v in ("bug", "content", "nan", "form")})
print("bug by arm", {a: sum(1 for k, v in failed.items() if v == "bug" and k[1] == a) for a in ("without", "with")})
flips = [k for k, v in failed.items() if k[1] == "without" and state.get((k[0], "with", k[2])) == "pass"]
print("flips", len(flips), {v: sum(1 for k in flips if failed[k] == v) for v in ("bug", "content", "nan", "form")})
rev = [k for k, v in failed.items() if k[1] == "with" and state.get((k[0], "without", k[2])) == "pass"]
print("reverse", len(rev), {v: sum(1 for k in rev if failed[k] == v) for v in ("bug", "content", "nan", "form")})
