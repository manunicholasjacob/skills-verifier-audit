#!/usr/bin/env python3
"""Experiment A helper: apply one mutation from mutation_study.py to a real
oracle output file on the host, and print the file name the mutated
artifact now has (or MISSING, or SKIP if the mutation does not apply).

Usage: python3 -I exp_a_mutate.py SNAPSHOT_TASK_DIR OUTPUT_FILE MUTATION
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "vendor"))
import mutation_study as ms  # noqa: E402
from derive_contract import derive  # noqa: E402


def main(task_dir, path, name):
    contract = derive(open(os.path.join(task_dir, "task.md"), encoding="utf-8", errors="replace").read())
    arts = [a for a in contract["artifacts"] if not a["path"].startswith("<")
            and a.get("format") in ("json", "csv", "tsv")]
    spec = dict(arts[0], path=path) if arts else {"path": path}
    fn = getattr(ms, name)
    before = set(os.listdir(os.path.dirname(path)))
    try:
        what = fn(path, spec)
    except Exception:
        what = None
    if what is None:
        print("SKIP")
        return 0
    if not os.path.exists(path):
        after = set(os.listdir(os.path.dirname(path))) - before
        print(sorted(after)[0] if after else "MISSING")
    else:
        print(os.path.basename(path))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
