#!/usr/bin/env python3
"""Draw the accuracy sample of PREREG_C.md: distinct (task, test, statement)
failures, 60 called form or nan_value and 60 called content, at most three
per task over both groups, seed 20270102. Form or nan failures are drawn
first because there are fewer of them; a group that cannot reach 60 under the
cap takes what there is.

Usage: python3 -I exp_c_sample.py DATA_DIR EXP_C_JSON BLIND_JSON KEY_JSON
BLIND_JSON goes to the readers (no class, model or arm); KEY_JSON keeps them.
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_b_ctrf import norm_test  # noqa: E402


def main(root, res, blind, key):
    pool = {}
    for r in json.load(open(res, encoding="utf-8"))["rows"]:
        for f in r["fired"]:
            if f["kind"] != "bug_match":
                pool.setdefault((r["task"], f["test"], f["statement"]), []).append((r, f))
    rng = random.Random(20270102)
    keys = sorted(pool)
    rng.shuffle(keys)
    used, picked = {}, []
    for grp in (("form", "nan_value"), ("content",)):
        n = 0
        for k in keys:
            if n == 60:
                break
            r, f = pool[k][0]
            if f["kind"] in grp and used.get(k[0], 0) < 3:
                used[k[0]] = used.get(k[0], 0) + 1
                n += 1
                picked.append((k, r, f))
    rng.shuffle(picked)
    B, K = [], []
    for i, (k, r, f) in enumerate(picked, 1):
        d = [x for x in os.listdir(os.path.join(root, "submissions", "skillsbench", "v1.1"))
             if x.endswith(f'__{r["model"]}-src-paper-v1') and ("-with-skills" in x) == (r["arm"] == "with")]
        run, trial = r["trial"].split("/", 1)
        p = os.path.join(root, "submissions", "skillsbench", "v1.1", d[0], run, trial, "verifier", "ctrf.json")
        t = next(t for t in json.load(open(p, encoding="utf-8"))["results"]["tests"]
                 if norm_test(t.get("name", "")) == f["test"] and t.get("status") not in ("passed", "skipped"))
        B.append({"id": i, "task": k[0], "test": k[1], "statement": k[2], "error": f["error"],
                  "trace": (t.get("trace") or t.get("message") or "")[-6000:]})
        K.append({"id": i, "task": k[0], "test": k[1], "kind": f["kind"], "model": r["model"], "arm": r["arm"], "trial": r["trial"]})
    for p, x in ((blind, B), (key, K)):
        json.dump(x, open(p, "w", encoding="utf-8", newline="\n"), indent=1)
    print(len(B), {g: sum(x["kind"] == g for x in K) for g in ("form", "nan_value", "content")}, len(used), "tasks")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))
