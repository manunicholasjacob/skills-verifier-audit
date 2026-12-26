#!/usr/bin/env python3
"""Trial-flow counts (the manuscript's Table 2), straight from the public trial
records. Standard library only; reads JSON and text, runs nothing.

Usage: python3 -I exp_b_flow.py DATA_DIR
DATA_DIR holds jobs/<job>/<run>/<task>__<id>/verifier/{reward.txt,ctrf.json}
"""
import collections
import json
import os
import sys

root = os.path.join(sys.argv[1], "jobs")
folders = 0
cells, reward, status = set(), {}, {}
for job in sorted(os.listdir(root)):
    model = job.split("-")[0]
    arm = "with" if "-with-" in job else "without"
    for run in sorted(os.listdir(os.path.join(root, job))):
        for trial in sorted(os.listdir(os.path.join(root, job, run))):
            folders += 1
            key = (model, arm, trial.rsplit("__", 1)[0])
            cells.add(key)
            v = os.path.join(root, job, run, trial, "verifier")
            rp, cp = os.path.join(v, "reward.txt"), os.path.join(v, "ctrf.json")
            if os.path.exists(rp):
                assert key not in reward, ("two scored trials in one cell", key)
                reward[key] = float(open(rp, encoding="utf-8").read().strip())
            if os.path.exists(cp):
                tests = json.load(open(cp, encoding="utf-8"))["results"]["tests"]
                bad = any(t["status"] not in ("passed", "skipped") for t in tests)
                status[key] = "none" if not tests else "fail" if bad else "pass"

pairs = [(m, t) for (m, a, t) in status if a == "without" and (m, "with", t) in status]
by_reward = [(m, t) for (m, a, t), r in reward.items()
             if a == "without" and r < 1 and reward.get((m, "with", t), 0) >= 1]
print(json.dumps({
    "trial_folders": folders,
    "cells": len(cells), "tasks": len({k[2] for k in cells}),
    "cells_with_reward": len(reward),
    "reward_but_no_ctrf": len(set(reward) - set(status)),
    "cells_with_ctrf": len(status), "ctrf_tasks": len({k[2] for k in status}),
    "ctrf_by_model": dict(sorted(collections.Counter(k[0] for k in status).items())),
    "ctrf_status": dict(sorted(collections.Counter(status.values()).items())),
    "pairs": len(pairs), "pair_tasks": len({t for _, t in pairs}),
    "fail_to_pass_by_reward": len(by_reward),
    "by_reward_without_both_reports": sorted("|".join(p) for p in by_reward if p not in pairs),
}, indent=1))
