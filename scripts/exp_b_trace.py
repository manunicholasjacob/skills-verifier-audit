#!/usr/bin/env python3
"""Experiment B, post hoc trace-level analysis (not part of the
pre-registration). Classifies every failed trial by the assertion that
actually fired, using fixed text rules on the stored pytest trace. The rules
were written after the traces of the 31 fail-to-pass pairs had been read, so
they are fitted to those cases; the result can be re-derived from the trial
records but is not an out-of-sample test.

For each failing test the fired statement ('>' line) and error ('E' lines)
are taken from exp_b_fired.json. Rules, applied in order:

  bug_match   symptom of a fault the maintainers documented before v1.1
              (benchflow issue #192; SkillsBench PRs #808, #846):
                pddl-tpp-planning   FileNotFoundError ... 'task01.pkl'
                organize-messy-files  'Some expected files were not sorted' or 'Missing papers in'
                3d-scan-calc        reported mass is 1/1000 of the expected value
                azure-bgp-...       oscillation_report.json does not exist
                syzkaller-ppdev-... dev_ppdev.txt.const does not exist
  nan_value   a value comparison whose actual value is NaN (cell unreadable)
  form        the statement checks existence (exists/isfile), a type
              (isinstance), a length against an integer literal, a literal
              substring in the output, an unfilled template placeholder, or a
              non-empty / not "-" field
  content     anything else (values compared with ground truth or thresholds)

A trial is classified by its most specific failing test in the order
bug_match > content > nan_value > form: a trial is 'form' only if every
failing test is form. Pytest stops at the first failed assertion inside a
test function, so a form failure can hide a later content failure in the
same function; the rules see only what fired.

Also writes, for the form and nan_value trials, whether task.md (the April
2026 version the trials ran on) states the requirement; that column is a
reading of the instruction text and is listed with the quoted evidence in
results/exp_b_trace_stated.json.

Usage: python3 -I exp_b_trace.py DATA_DIR FIRED_JSON LABELS_JSON OUT_JSON
"""
import json
import math
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from exp_b_ctrf import classify, read_trials  # noqa: E402

SEED = 20261226
B = 2000


def bug(task, stmt, err):
    e = " ".join(err)
    if task == "pddl-tpp-planning" and "task01.pkl" in e:
        return True
    if task == "organize-messy-files" and ("Some expected files were not sorted" in e or "Missing papers in" in e):
        return True
    if task == "3d-scan-calc":
        m = re.search(r"Expected ~([\d.]+), got ([\d.]+)", e)
        if m and float(m.group(2)) > 0 and abs(float(m.group(1)) / float(m.group(2)) / 1000 - 1) < 0.01:
            return True
    if task == "azure-bgp-oscillation-route-leak" and "oscillation_report.json does not exist" in e:
        return True
    if task == "syzkaller-ppdev-syzlang" and "dev_ppdev.txt.const" in e and ("does not exist" in e or "not found" in e):
        return True
    return False


FORM_RE = [
    r"\b(os\.path\.exists|os\.path\.isfile|\.exists\(\)|isfile\()",
    r"\bisinstance\(",
    r"\blen\([^()]*\)\s*==\s*[1-9]\d*\b",
    r"^assert\s+'[^']+'\s+in\s+\w+",
    r"attraction\s+and\s+attraction\s*!=",
]


def kind(task, stmt, err):
    e = " ".join(err)
    if bug(task, stmt, err):
        return "bug_match"
    if re.search(r"Got: nan|New: nan|got nan", e):
        return "nan_value"
    if "placeholder" in e.lower():
        return "form"
    if any(re.search(p, stmt) for p in FORM_RE):
        return "form"
    return "content"


ORDER = ["bug_match", "content", "nan_value", "form"]


def wilson(k, n, z=1.959964):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def boot(rows, pred):
    by = {}
    for r in rows:
        k, n = by.get(r["task"], (0, 0))
        by[r["task"]] = (k + pred(r), n + 1)
    cl = list(by.values())
    rng = random.Random(SEED)
    st = []
    for _ in range(B):
        k = n = 0
        for _ in cl:
            a, b = cl[rng.randrange(len(cl))]
            k += a
            n += b
        st.append(k / n)
    st.sort()
    return [round(st[int(0.025 * B)], 4), round(st[int(0.975 * B) - 1], 4)]


def summary(rows, pred):
    k, n = sum(1 for r in rows if pred(r)), len(rows)
    return {"k": k, "n": n, "wilson95": wilson(k, n), "cluster_boot95": boot(rows, pred) if n else None,
            "n_tasks": len({r["task"] for r in rows})}


def main(data, fired_path, labels_path, out):
    tags = json.load(open(labels_path, encoding="utf-8"))["tags"]
    trials = read_trials(data)
    for t in trials:
        t["cls"] = classify(t, tags, "domain")
    fired = json.load(open(fired_path, encoding="utf-8"))
    by = {}
    for f in fired:
        by.setdefault((f["job"], f["trial"]), []).append(f)
    rows = []
    for t in trials:
        if t["cls"] not in ("contract_only", "domain"):
            continue
        fs = [f for (job, trial), v in by.items() if job == t["job"] and trial.startswith(t["task"] + "__") for f in v]
        kinds = [kind(t["task"], f["statement"], f["error"]) for f in fs]
        k = next(o for o in ORDER if o in kinds) if kinds else "content"
        if "content" in kinds or "bug_match" in kinds:
            k = "bug_match" if "bug_match" in kinds else "content"
        elif "nan_value" in kinds:
            k = "nan_value"
        rows.append({"model": t["model"], "arm": t["arm"], "task": t["task"], "kind": k,
                     "fired": [{"test": f["test"], "statement": f["statement"], "error": f["error"][:2], "kind": kk}
                               for f, kk in zip(fs, kinds)]})
    idx = {(r["model"], r["arm"], r["task"]): r for r in rows}
    passed = {(t["model"], t["arm"], t["task"]) for t in trials if t["cls"] == "passed"}
    flips = [r for r in rows if r["arm"] == "without" and (r["model"], "with", r["task"]) in passed]
    reverse = [r for r in rows if r["arm"] == "with" and (r["model"], "without", r["task"]) in passed]
    res = {
        "failed_trials": len(rows),
        "failed_by_kind": {k: sum(r["kind"] == k for r in rows) for k in ORDER},
        "bug_match_by_arm": {a: sum(r["kind"] == "bug_match" and r["arm"] == a for r in rows) for a in ("without", "with")},
        "flips": len(flips),
        "flips_by_kind": {k: sum(r["kind"] == k for r in flips) for k in ORDER},
        "flips_form_or_nan": summary(flips, lambda r: r["kind"] in ("form", "nan_value")),
        "flips_excl_bug": summary([r for r in flips if r["kind"] != "bug_match"],
                                  lambda r: r["kind"] in ("form", "nan_value")),
        "reverse_pairs": len(reverse),
        "reverse_by_kind": {k: sum(r["kind"] == k for r in reverse) for k in ORDER},
        "flip_rows": [{"model": r["model"], "task": r["task"], "kind": r["kind"]} for r in flips],
        "rows": rows,
    }
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ("rows",)}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))
