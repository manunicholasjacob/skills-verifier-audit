#!/usr/bin/env python3
"""Experiment C (PREREG_C.md): the frozen trace rules of Experiment B on the
paper-v1 trials of seven further models.

Usage: python3 -I exp_c.py DATA_DIR OUT_JSON
DATA_DIR holds submissions/skillsbench/v1.1/<dir>/<run>/<task>__<id>/verifier/.
The data folder is untrusted: only JSON and reward.txt are read.
"""
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from exp_b_ctrf import norm_test  # noqa: E402
from exp_b_fired import fired  # noqa: E402
from exp_b_trace import kind  # noqa: E402

SEED, B = 20270101, 10000
CLASSES = ["bug_match", "content", "nan_value", "form"]
PATH_STMT = re.compile(r"\b(os\.path\.exists|os\.path\.isfile|\.exists\(\)|isfile\()")
PATH_ERR = re.compile(r"does not exist|not found at|No such file or directory|FileNotFoundError|Missing (output|file)", re.I)
NAME_STMT = re.compile(r"^assert\s+\S+\s+in\s+\S+")
NAME_ERR = re.compile(r"not found in|KeyError|is not in", re.I)


def missing(stmt, errs):
    e = " ".join(errs)
    return bool(PATH_STMT.search(stmt) or PATH_ERR.search(e) or (NAME_STMT.search(stmt) and NAME_ERR.search(e)))


def read(root):
    base = os.path.join(root, "submissions", "skillsbench", "v1.1")
    out = []
    for d in sorted(os.listdir(base)):
        if not d.endswith("-src-paper-v1"):
            continue
        model = d.split("__", 1)[1][: -len("-src-paper-v1")]
        arm = "with" if "-with-skills" in d else "without"
        for run in sorted(os.listdir(os.path.join(base, d))):
            rdir = os.path.join(base, d, run)
            if not os.path.isdir(rdir):
                continue
            for trial in sorted(os.listdir(rdir)):
                v = os.path.join(rdir, trial, "verifier")
                if not os.path.isdir(v):
                    continue
                rec = {"model": model, "arm": arm, "task": trial.split("__", 1)[0], "trial": f"{run}/{trial}",
                       "reward": None, "cls": None, "fired": []}
                rp = os.path.join(v, "reward.txt")
                if os.path.exists(rp):
                    try:
                        rec["reward"] = float(open(rp, encoding="utf-8").read().strip())
                    except ValueError:
                        pass
                tests = None
                cp = os.path.join(v, "ctrf.json")
                if os.path.exists(cp):
                    try:
                        tests = json.load(open(cp, encoding="utf-8"))["results"]["tests"]
                    except (ValueError, KeyError, TypeError):
                        tests = None
                if not tests:
                    rec["cls"] = "no_report"
                else:
                    bad = [t for t in tests if t.get("status") not in ("passed", "skipped")]
                    for t in bad:
                        s, e = fired(t.get("trace") or t.get("message"))
                        rec["fired"].append({"test": norm_test(t.get("name", "")), "statement": s, "error": e,
                                             "kind": kind(rec["task"], s, e), "missing": missing(s, e)})
                    ks = {f["kind"] for f in rec["fired"]}
                    rec["cls"] = next((k for k in CLASSES if k in ks), "pass")
                out.append(rec)
    return out


def cells(trials, classes, usable, label):
    by = {}
    for t in trials:
        if usable(t):
            by.setdefault((t["model"], t["task"]), {"with": [], "without": []})[t["arm"]].append(label(t))
    rows = []
    for (m, task), a in sorted(by.items()):
        if a["with"] and a["without"]:
            d = {k: a["without"].count(k) / len(a["without"]) - a["with"].count(k) / len(a["with"]) for k in classes}
            rows.append({"model": m, "task": task, "drop": d, "lift": -d["pass"]})
    return rows


def decompose(rows, numer, classes):
    by = {}
    for r in rows:
        by.setdefault(r["task"], []).append(r)
    agg = [(len(v), sum(r["lift"] for r in v), {k: sum(r["drop"][k] for r in v) for k in classes}) for v in by.values()]
    fail = [k for k in classes if k != "pass"]

    def stat(s):
        n = sum(a for a, _, _ in s)
        lift = sum(b for _, b, _ in s) / n
        dr = {k: sum(c[k] for _, _, c in s) / n for k in fail}
        num = sum(dr[k] for k in numer)
        return lift, dr, num, (num / lift if lift else float("nan"))

    point = stat(agg)
    rng = random.Random(SEED)
    draws = [stat([agg[rng.randrange(len(agg))] for _ in agg]) for _ in range(B)]

    def ci(f):
        x = sorted(f(d) for d in draws)
        return [round(x[int(0.025 * B)], 7), round(x[int(0.975 * B) - 1], 7)]
    return {"cells": len(rows), "tasks": len(by), "lift": round(point[0], 7), "lift95": ci(lambda d: d[0]),
            "drops": {k: [round(point[1][k], 7), ci(lambda d, k=k: d[1][k])] for k in fail},
            "numerator": round(point[2], 7), "numerator95": ci(lambda d: d[2]),
            "S": round(point[3], 7), "S95": ci(lambda d: d[3])}


def main(root, out):
    tr = read(root)
    res = {"trials": len(tr), "class_counts": {}}
    for t in tr:
        k = f'{t["model"]}|{t["arm"]}|{t["cls"]}'
        res["class_counts"][k] = res["class_counts"].get(k, 0) + 1
    cl = CLASSES + ["pass"]
    usable = lambda t: t["cls"] != "no_report"  # noqa: E731
    rows = cells(tr, cl, usable, lambda t: t["cls"])
    p = decompose(rows, ("form", "nan_value"), cl)
    res["primary"] = p
    if p["lift95"][0] <= 0 <= p["lift95"][1]:
        res["verdict"] = "no verdict: lift interval includes zero"
    elif p["S95"][1] < 0.10:
        res["verdict"] = "fewer form failures explain little of the lift"
    elif p["S95"][0] > 0.25:
        res["verdict"] = "a substantial share"
    else:
        res["verdict"] = "between"
    cl2 = cl + ["no_report"]
    res["sensitivity_no_report_as_failure"] = decompose(
        cells(tr, cl2, lambda t: t["cls"] != "no_report" or t["reward"] == 0, lambda t: t["cls"]), ("form", "nan_value"), cl2)
    cl3 = ["missing_only", "other", "pass"]
    lab3 = lambda t: "pass" if t["cls"] == "pass" else ("missing_only" if all(f["missing"] for f in t["fired"]) else "other")  # noqa: E731
    res["missing_only"] = decompose(cells(tr, cl3, usable, lab3), ("missing_only",), cl3)
    res["by_model"] = {}
    for m in sorted({r["model"] for r in rows}):
        res["by_model"][m] = decompose([r for r in rows if r["model"] == m], ("form", "nan_value"), cl)
    res["form_share_of_failures"] = {}
    for arm in ("without", "with"):
        f = [t for t in tr if t["arm"] == arm and t["cls"] in CLASSES]
        res["form_share_of_failures"][arm] = [sum(t["cls"] in ("form", "nan_value") for t in f), len(f)]
    pos = {(r["model"], r["task"]): r["lift"] for r in rows if r["lift"] > 0}
    num = 0.0
    for c, lift in pos.items():
        f = [t for t in tr if (t["model"], t["task"]) == c and t["arm"] == "without" and t["cls"] in CLASSES]
        num += lift * sum(t["cls"] in ("form", "nan_value") for t in f) / len(f)
    res["lift_weighted_form_share_positive_cells"] = [round(num / sum(pos.values()), 4) if pos else None, len(pos)]
    res["rows"] = [t for t in tr if t["cls"] not in ("pass",)]
    res["all_trials"] = tr
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ("rows", "class_counts", "all_trials")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
