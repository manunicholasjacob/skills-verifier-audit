#!/usr/bin/env python3
"""Experiment B, post hoc: extract the assertion that actually fired in every
failing test of every trial with a CTRF report (pytest marks the failing
statement with '>' and the error with 'E').

Writes one row per failing test: trial key, task, test, the failing
statement and the first error lines. Trial data is untrusted: run with
`python -I`; only JSON is read.

Usage: python3 -I exp_b_fired.py DATA_DIR OUT_JSON
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from exp_b_ctrf import norm_test  # noqa: E402


def fired(trace):
    lines = (trace or "").splitlines()
    stmt = [ln[1:].strip() for ln in lines if ln.startswith(">")]
    errs = [ln[1:].strip() for ln in lines if ln.startswith("E ")]
    return (stmt[-1] if stmt else ""), errs[:4]


def main(root, out):
    rows = []
    jobs = os.path.join(root, "jobs")
    for job in sorted(os.listdir(jobs)):
        for run in sorted(os.listdir(os.path.join(jobs, job))):
            rdir = os.path.join(jobs, job, run)
            if not os.path.isdir(rdir):
                continue
            for trial in sorted(os.listdir(rdir)):
                p = os.path.join(rdir, trial, "verifier", "ctrf.json")
                if not os.path.exists(p):
                    continue
                d = json.load(open(p, encoding="utf-8"))
                for t in d.get("results", {}).get("tests", []):
                    if t.get("status") in ("passed", "skipped"):
                        continue
                    stmt, errs = fired(t.get("trace") or t.get("message"))
                    rows.append({"job": job, "trial": trial, "task": trial.split("__", 1)[0],
                                 "test": norm_test(t.get("name", "")), "statement": stmt, "error": errs})
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rows, fh, indent=1)
    print(f"{len(rows)} failing tests")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
