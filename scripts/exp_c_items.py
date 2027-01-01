#!/usr/bin/env python3
"""List every distinct failure for labelling (PREREG_C.md, Amendment 1).
Usage: python3 -I exp_c_items.py DATA_DIR EXP_C_JSON OUT_DIR N_BATCHES
Writes OUT_DIR/items_k.json for the readers and OUT_DIR/map.json."""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_b_ctrf import norm_test  # noqa: E402


def mask(err):
    e = re.sub(r"0x[0-9a-f]+", "0x", " ".join(err))[:300]
    return re.sub(r"\d+(?:\.\d+)?(?:e[+-]?\d+)?", lambda m: "0" if float(m.group(0)) == 0 else "#", e)


def key(task, f):
    return "\x1f".join((task, f["test"], f["statement"], mask(f["error"])))


def main(root, res, out, n):
    base = os.path.join(root, "submissions", "skillsbench", "v1.1")
    dirs = os.listdir(base)
    items = {}
    for r in json.load(open(res, encoding="utf-8"))["rows"]:
        for f in r["fired"]:
            items.setdefault(key(r["task"], f), (r, f))
    keys = sorted(items)
    ids = {k: i for i, k in enumerate(keys, 1)}
    L = []
    for k in keys:
        r, f = items[k]
        d = next(x for x in dirs if x.endswith(f'__{r["model"]}-src-paper-v1') and ("-with-skills" in x) == (r["arm"] == "with"))
        run, trial = r["trial"].split("/", 1)
        T = json.load(open(os.path.join(base, d, run, trial, "verifier", "ctrf.json"), encoding="utf-8"))["results"]["tests"]
        t = next(t for t in T if norm_test(t.get("name", "")) == f["test"] and t.get("status") not in ("passed", "skipped"))
        tr = t.get("trace") or t.get("message") or ""
        L.append({"id": ids[k], "task": r["task"], "test": f["test"], "statement": f["statement"],
                  "error": " ".join(f["error"])[:600], "trace_end": tr[-1800:]})
    os.makedirs(out, exist_ok=True)
    n = int(n)
    size = -(-len(L) // n)
    for b in range(n):
        part, seen = L[b * size:(b + 1) * size], None
        for x in part:  # the same test's trace is shown once in a row
            cur = (x["task"], x["test"])
            if cur == seen:
                x["trace_end"] = x["trace_end"][-400:]
            seen = cur
        json.dump(part, open(os.path.join(out, f"items_{b + 1}.json"), "w", encoding="utf-8", newline="\n"), indent=1)
    json.dump(ids, open(os.path.join(out, "map.json"), "w", encoding="utf-8", newline="\n"), indent=0)
    print(len(L), "items", size, "per batch")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))
