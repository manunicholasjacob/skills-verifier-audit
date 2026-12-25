#!/usr/bin/env python3
"""Second, independent count of the Experiment B primary numbers (no code
shared with exp_b_ctrf.py). Usage: python3 -I exp_b_verify.py DATA_DIR LABELS_JSON"""
import glob
import json
import os
import sys

data, labels = sys.argv[1], json.load(open(sys.argv[2], encoding="utf-8"))["tags"]
by = {}
for path in glob.glob(os.path.join(data, "jobs", "*", "*", "*", "verifier", "ctrf.json")):
    parts = os.path.normpath(path).split(os.sep)
    job, trial = parts[-5], parts[-3]
    task = trial.rsplit("__", 1)[0]
    model = job.split("-")[0]
    arm = "without" if "without-skills" in job else "with"
    tests = json.load(open(path, encoding="utf-8"))["results"]["tests"]
    bad = []
    for t in tests:
        if t["status"] in ("passed", "skipped"):
            continue
        n = t["name"].split("::", 1)[-1].split("[")[0]
        lab = labels.get(task, {}).get(n)
        if lab is None:
            cands = [v for k, v in labels.get(task, {}).items() if k.split("::")[-1] == n]
            lab = cands[0] if len(cands) == 1 else "UNMATCHED"
        bad.append(lab)
    by[(model, arm, task)] = bad
state = {}
for k, bad in by.items():
    if "UNMATCHED" in bad:
        state[k] = "x"
    elif not bad:
        state[k] = "pass"
    else:
        state[k] = "contract" if all(b == "contract" for b in bad) else "domain"
fails = {a: [k for k, s in state.items() if k[1] == a and s in ("contract", "domain")] for a in ("without", "with")}
for a in fails:
    print(a, "failed", len(fails[a]), "contract-only", sum(state[k] == "contract" for k in fails[a]))
flips = [k for k in fails["without"] if state.get((k[0], "with", k[2])) == "pass"]
print("flips", len(flips), "contract-only", sum(state[k] == "contract" for k in flips))
