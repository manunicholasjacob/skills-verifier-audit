#!/usr/bin/env python3
"""Second count of Experiment A, straight from the per-task TSV files and written from PREREG_A.md.

Usage: exp_a_recount.py RUN_DIR [EXP_A_JSON]   (with the JSON, every count is compared)
"""
import csv
import glob
import json
import os
import random
import sys
from collections import Counter, defaultdict

FORM = ("mut_wrong_name", "mut_key_drift", "mut_wrap", "mut_number_strings",
        "mut_rename_column", "mut_index_column", "mut_scientific_same")
cells, left_out = {}, {}
for path in sorted(glob.glob(os.path.join(sys.argv[1], "*", "*.tsv"))):
    with open(path, encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.reader(fh, delimiter="\t") if r]
    head, body = rows[0], [dict(zip(rows[0], r)) for r in rows[1:]]
    name = os.path.basename(path)[:-4]
    got = defaultdict(list)
    for r in body:
        got[r["mutation"]].append(r.get("reward", ""))

    def score(x):
        try:
            return float(x)
        except ValueError:
            return None
    first = [v for k, vs in got.items() if k.upper().startswith("ORACLE") for v in vs]
    same = got.get("mut_same", [])
    if not first or any(score(v) != 1 for v in first) or not same or any(score(v) != 1 for v in same):
        left_out[name] = (first, same)
        continue
    for m, vs in got.items():
        if m.startswith("mut_"):
            s = score(vs[-1])
            cells[name, m] = s is None or s < 1
tasks = sorted({t for t, _ in cells})
n, k = Counter(m for _, m in cells), Counter(m for (_, m), bad in cells.items() if bad)
print("tasks used", len(tasks), "left out", left_out)
for m in sorted(n):
    print(f"{m:22s} {k[m]:3d}/{n[m]}")
form = {t: [bad for (u, m), bad in cells.items() if u == t and m in FORM] for t in tasks}
K, N = sum(map(sum, form.values())), sum(map(len, form.values()))
rng = random.Random(7)
boot = []
for _ in range(10000):
    pick = [form[rng.choice(tasks)] for _ in tasks]
    d = sum(map(len, pick))
    if d:
        boot.append(sum(map(sum, pick)) / d)
boot.sort()
print(f"form only {K}/{N} = {K / N:.4f}  [{boot[249]:.4f}, {boot[9749]:.4f}]")
if len(sys.argv) > 2:
    J = json.load(open(sys.argv[2], encoding="utf-8"))
    bad = []
    if (J["primary_form_only"]["failed"], J["primary_form_only"]["n"]) != (K, N):
        bad.append("primary")
    for m in n:
        if m in J["by_mutation"] and (J["by_mutation"][m]["failed"], J["by_mutation"][m]["n"]) != (k[m], n[m]):
            bad.append(m)
    print("differences:", bad or "none")
    sys.exit(bool(bad))
