#!/usr/bin/env python3
"""Confirm that the headline counts are identical across SkillsBench v1.0,
v1.1 and main at c4fd665. Prints one row per number and exits non-zero on
any difference.

Usage: python3 compare_versions.py RESULTS_DIR
"""
import json
import os
import sys

LABELS = ["v1.0-adapted", "v1.1", "main-c4fd665"]


def row(res, label):
    c = json.load(open(os.path.join(res, f"coverage_analysis_{label}.json")))
    r = json.load(open(os.path.join(res, f"recoverability_{label}.json")))
    m = json.load(open(os.path.join(res, f"mutation_study_{label}.json")))
    return {
        "verifiers": c["total_verifiers"], "all_or_nothing": c["binary_reward"],
        "any_mechanical": c["assertion_classes"]["any_mechanical"],
        "tasks_with_asserted_outputs": r["tasks_with_asserted_outputs"],
        "fully_recovered": r["fully_recovered"],
        "path_recall": f'{r["path_recall"]["found"]}/{r["path_recall"]["asserted"]}',
        "mutations_caught": f'{m["caught"]}/{m["applied"]}',
        "declared": "/".join(map(str, m["by_fields_declared"]["declared"])),
        "undeclared": "/".join(map(str, m["by_fields_declared"]["undeclared"])),
    }


def main(res):
    rows = {lab: row(res, lab) for lab in LABELS}
    keys = list(rows[LABELS[0]])
    diff = 0
    print(f"{'number':<30}" + "".join(f"{lab:>16}" for lab in LABELS))
    for k in keys:
        vals = [str(rows[lab][k]) for lab in LABELS]
        diff += len(set(vals)) > 1
        print(f"{k:<30}" + "".join(f"{v:>16}" for v in vals))
    print("identical across versions" if not diff else f"{diff} numbers differ")
    return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
