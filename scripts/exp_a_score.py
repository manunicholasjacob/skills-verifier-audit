#!/usr/bin/env python3
"""Score Experiment A (PREREG_A.md, Amendments 1 to 4). Committed before any
mutated run.

Usage: python3 -I exp_a_score.py TSV_DIR LABELS_JSON OUT_JSON
"""
import glob
import json
import os
import random
import sys

SEED, B = 20261227, 10000
FORM = {"mut_wrong_name": "file_name", "mut_key_drift": "key_or_column_names", "mut_rename_column": "key_or_column_names",
        "mut_wrap": "top_level_shape", "mut_index_column": "column_set", "mut_number_strings": "number_format",
        "mut_scientific_same": "number_format"}


def num(r):
    try:
        return float(r)
    except ValueError:
        return 0.0  # no reward written


def boot(rows, stat):
    by = {}
    for r in rows:
        by.setdefault(r["task"], []).append(r)
    cl = [by[k] for k in sorted(by)]
    rng = random.Random(SEED)
    x = []
    for _ in range(B):
        s = [r for _ in cl for r in cl[rng.randrange(len(cl))]]
        v = stat(s)
        if v is not None:
            x.append(v)
    x.sort()
    return [round(x[int(0.025 * len(x))], 4), round(x[int(0.975 * len(x)) - 1], 4)] if x else None


def share(rows):
    return sum(r["fail"] for r in rows) / len(rows) if rows else None


def summ(rows):
    return {"failed": sum(r["fail"] for r in rows), "n": len(rows), "tasks": len({r["task"] for r in rows}),
            "share": round(share(rows), 4) if rows else None, "boot95": boot(rows, share) if rows else None}


def diff(rows):
    s = share([r for r in rows if r["stated"] == "stated"])
    u = share([r for r in rows if r["stated"] == "not_stated"])
    return None if s is None or u is None else s - u


def main(d, labels, out):
    lab = json.load(open(labels, encoding="utf-8"))["labels"]
    status, rows, no_reward = {}, [], 0
    for p in sorted(glob.glob(os.path.join(d, "**", "*.tsv"), recursive=True)):
        L = [ln.rstrip("\n").split("\t") for ln in open(p, encoding="utf-8")]
        L = [x for x in L if x[0] != "task"]
        t = L[0][0]
        muts = {x[1]: x for x in L[1:]}
        if L[0][1] == "BUILD_FAILED":
            status[t] = "image did not build"
        elif L[0][3] != "1":
            status[t] = f"oracle scored {L[0][3]}"
        elif not L[0][2]:
            status[t] = "no deliverable found"
        elif num(muts.get("mut_same", ["", "", "", "NA"])[3]) < 1:
            status[t] = "unchanged rewrite did not score 1"
        else:
            status[t] = "used"
            for m, x in muts.items():
                no_reward += x[3] == "NA"
                rows.append({"task": t, "mut": m, "reward": x[3], "fail": num(x[3]) < 1, "file": L[0][2],
                             "stated": lab[t][FORM[m]]["label"] if m in FORM else None})
    form = [r for r in rows if r["mut"] in FORM]
    res = {"tasks": status, "used": sum(v == "used" for v in status.values()), "no_reward_written": no_reward,
           "primary_form_only": summ(form),
           "by_mutation": {m: summ([r for r in rows if r["mut"] == m]) for m in sorted({r["mut"] for r in rows})},
           "stated": {k: summ([r for r in form if r["stated"] == k]) for k in ("stated", "partly", "not_stated")},
           "stated_minus_not_stated": [round(diff(form), 4), boot(form, diff)] if form and diff(form) is not None else None,
           "rows": rows}
    ci = res["primary_form_only"]["boot95"] or [0, 1]
    res["verdict"] = ("the verifiers are strict on form" if ci[0] > 0.5 else
                      "the verifiers are lenient on form" if ci[1] < 0.2 else "mixed")
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
