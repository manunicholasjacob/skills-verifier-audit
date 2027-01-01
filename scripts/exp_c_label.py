#!/usr/bin/env python3
"""Experiment C with every distinct failure labelled (PREREG_C.md, Amendment 1).
Usage: python3 -I exp_c_label.py EXP_C_TRIALS_JSON LABEL_DIR OUT_JSON [THIRD_JSON]
EXP_C_TRIALS_JSON is exp_c.py output with the key all_trials; LABEL_DIR holds
map.json and A_k.json, B_k.json. Without THIRD_JSON the ids that need a third
reader are written to LABEL_DIR/third_ids.json."""
import glob
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_c import cells, decompose  # noqa: E402
from exp_c_items import key  # noqa: E402

CL = ["bug_match", "content", "form"]
ZL = {"earthquake-plate-calculation", "protein-expression-analysis", "flood-risk-analysis"}


def load(d, r):
    out = {}
    for p in sorted(glob.glob(os.path.join(d, f"{r}_*.json"))):
        for x in json.load(open(p, encoding="utf-8")):
            assert x["id"] not in out and x["label"] in ("form", "content", "unclear"), (p, x)
            out[x["id"]] = x["label"]
    return out


def kappa(a, b):
    n = len(a)
    po = sum(a[i] == b[i] for i in a) / n
    ca, cb = Counter(a.values()), Counter(b.values())
    pe = sum(ca[k] * cb[k] for k in ca) / n / n
    return round(po, 4), round((po - pe) / (1 - pe), 4)


def classify(t, lab, ids, unclear_form=False):
    if t["cls"] in ("pass", "no_report", "bug_match"):
        return t["cls"]
    ls = [lab[ids[key(t["task"], f)]] for f in t["fired"]]
    return "form" if all(x == "form" or (unclear_form and x == "unclear") for x in ls) else "content"


def run(tr, lab, ids, **k):
    rows = cells([t for t in tr if t["cls"] != "no_report"], CL + ["pass"], lambda t: True, lambda t: classify(t, lab, ids, **k))
    return rows, decompose(rows, ("form",), CL + ["pass"])


def main(trials, d, out, third=None):
    tr = json.load(open(trials, encoding="utf-8"))["all_trials"]
    ids = json.load(open(os.path.join(d, "map.json"), encoding="utf-8"))
    A, B = load(d, "A"), load(d, "B")
    assert set(A) == set(B) == set(ids.values()), (len(A), len(B), len(ids))
    dis = sorted(i for i in A if A[i] != B[i])
    res = {"items": len(A), "reader_A": Counter(A.values()), "reader_B": Counter(B.values()),
           "agreement_and_kappa": kappa(A, B), "disagreements": len(dis)}
    if not third:
        json.dump(dis, open(os.path.join(d, "third_ids.json"), "w"))
        print(json.dumps(res))
        return 0
    T = {x["id"]: x["label"] for x in json.load(open(third, encoding="utf-8"))}
    assert set(T) == set(dis)
    F = {i: (A[i] if A[i] == B[i] else T[i]) for i in A}
    res["final"] = Counter(F.values())
    rows, res["labelled"] = run(tr, F, ids)
    lo, hi = res["labelled"]["S95"]
    l0, l1 = res["labelled"]["lift95"]
    res["verdict"] = ("no verdict" if l0 <= 0 <= l1 else "explain little" if hi < 0.10 else
                      "a substantial share" if lo > 0.25 else "between")
    res["sensitivity"] = {"unclear_as_form": run(tr, F, ids, unclear_form=True)[1], "reader_A": run(tr, A, ids)[1],
                          "reader_B": run(tr, B, ids)[1],
                          "without_zhang_long_tasks": decompose([r for r in rows if r["task"] not in ZL], ("form",), CL + ["pass"])}
    loo = []
    for t in sorted({r["task"] for r in rows}):
        k = [r for r in rows if r["task"] != t]
        loo.append((round(sum(r["drop"]["form"] for r in k) / sum(r["lift"] for r in k), 4), t))
    res["leave_one_task_out_S"] = [min(loo), max(loo)]
    res["by_model"] = {m: decompose([r for r in rows if r["model"] == m], ("form",), CL + ["pass"]) for m in sorted({r["model"] for r in rows})}
    res["form_share_of_failures"] = {}
    for arm in ("without", "with"):
        c = [classify(t, F, ids) for t in tr if t["arm"] == arm and t["cls"] not in ("pass", "no_report")]
        res["form_share_of_failures"][arm] = [c.count("form"), len(c)]
    bt = {}
    for r in rows:
        bt.setdefault(r["task"], [0.0, 0.0, 0])
        bt[r["task"]][0] += r["drop"]["form"] / len(rows)
        bt[r["task"]][1] += r["lift"] / len(rows)
        bt[r["task"]][2] += 1
    res["form_drop_by_task"] = sorted(([t, round(a, 5), round(b, 5), n] for t, (a, b, n) in bt.items() if a), key=lambda x: -abs(x[1]))
    json.dump(res, open(out, "w", encoding="utf-8", newline="\n"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ("by_model",)}, indent=1)[:6000])
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))
