#!/usr/bin/env python3
"""Measure how much of SkillsBench's mechanical failure surface a contract can express.

For every public SkillsBench verifier, classify the assertions it makes:

  path      - the artifact must exist at an exact absolute path
  schema    - specific key or column names must be present
  numfmt    - numeric formatting, rounding, or precision is asserted
  complete  - no missing/empty values, or a row/record count bound
  domain    - the assertion compares values against ground truth

The first four are *mechanical*: they are satisfied by conforming to a stated
output contract, independent of whether the domain reasoning was any good. They
are also the ones a domain-general skill can address on an unseen task.

Prints a coverage table and the per-task detail behind it.

Usage:
    python3 coverage_analysis.py /path/to/skillsbench [--detail]
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter

PATH_RE = re.compile(r"""['"](/root/[^'"]+)['"]""")

RATIO_RE = re.compile(
    r"(PASSED|passed|num_passed|n_success|passed_tests|correct)\s*\}?\s*/\s*[$\{]*\s*"
    r"(TOTAL|total|n_total|total_tests|len)", re.I)
LITERAL_RE = re.compile(r"""echo\s+["']?[01]["']?\s*>\s*/logs/verifier/reward\.txt""")

SIGNALS = {
    "path": [
        r"os\.path\.exists", r"Path\([^)]*\)\.exists", r"os\.path\.isfile",
        r"assert .*\.exists\(\)",
    ],
    "schema": [
        r"\.columns", r"required_columns", r"expected_columns", r"in\s+data\b",
        r"\bkeys\(\)", r"required_keys", r"expected_keys", r"\.get\(['\"]",
        r"fieldnames", r"sheetnames", r"assert\s+['\"]?\w+['\"]?\s+in\s+\w+",
    ],
    "numfmt": [
        r"round\(", r"pytest\.approx", r"isclose", r"rel_tol", r"abs_tol",
        r"tolerance", r"TOLERANCE", r"decimal", r"\{:.\d+f\}", r"%\.\d+f",
        r"scientific", r"\.2f",
    ],
    "complete": [
        r"isna\(|isnull\(|notna\(", r"len\(\w+\)\s*==", r"shape\[0\]",
        r"no_missing", r"dropna", r"empty", r"!=\s*['\"]{2}", r"strip\(\)\s*!=",
    ],
}


def classify(text: str) -> set[str]:
    found = set()
    for label, patterns in SIGNALS.items():
        for pat in patterns:
            if re.search(pat, text):
                found.add(label)
                break
    return found


def analyse(root: str, detail: bool = False) -> int:
    tasks_dir = os.path.join(root, "tasks")
    if not os.path.isdir(tasks_dir):
        print(f"not a skillsbench checkout (no tasks/ under {root})")
        return 2

    per_task = []
    counts = Counter()
    binary_tasks = 0
    partial_tasks = 0
    graded_tasks = 0
    total = 0

    for name in sorted(os.listdir(tasks_dir)):
        vpath = os.path.join(tasks_dir, name, "verifier", "test_outputs.py")
        if not os.path.exists(vpath):
            continue
        total += 1
        with open(vpath, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()

        labels = classify(text)
        paths = sorted(set(PATH_RE.findall(text)))
        n_tests = len(re.findall(r"def (test_\w+)", text))

        shpath = os.path.join(tasks_dir, name, "verifier", "test.sh")
        reward = "graded"
        if os.path.exists(shpath):
            with open(shpath, "r", encoding="utf-8", errors="replace") as fh:
                sh = fh.read()
            vdir = os.path.join(tasks_dir, name, "verifier")
            # a helper script that test.sh calls may write the reward itself
            # (tictoc-unnecessary-abort-detection: score_outputs.py)
            helper_writes = any(
                f.endswith(".py") and f != "test_outputs.py" and f in sh and
                "reward.txt" in open(os.path.join(vdir, f), encoding="utf-8", errors="replace").read()
                for f in os.listdir(vdir))
            if RATIO_RE.search(sh) or "PERCENTAGE" in sh:
                reward = "partial"
                partial_tasks += 1
            elif helper_writes:
                reward = "graded"
                graded_tasks += 1
            elif LITERAL_RE.search(sh):
                reward = "binary"
                binary_tasks += 1
            else:
                graded_tasks += 1
        else:
            graded_tasks += 1

        for label in labels:
            counts[label] += 1
        if labels & {"path", "schema", "numfmt", "complete"}:
            counts["any_mechanical"] += 1

        per_task.append((name, sorted(labels), len(paths), n_tests, reward))

    print("=" * 74)
    print(f"SkillsBench public corpus: {total} verifiers")
    print("=" * 74)
    print()
    print(f"  reward is all-or-nothing            {binary_tasks:3d}  ({100*binary_tasks/total:.0f}%)")
    print(f"  reward is partial credit            {partial_tasks:3d}  ({100*partial_tasks/total:.0f}%)")
    print(f"  reward is a continuous score        {graded_tasks:3d}  ({100*graded_tasks/total:.0f}%)")
    print()
    print("  Assertion classes present in the verifier:")
    for label in ("path", "schema", "numfmt", "complete"):
        c = counts[label]
        print(f"    {label:<10} {c:3d} tasks  ({100*c/total:.0f}%)")
    print()
    print(f"  tasks with >=1 mechanical assertion  {counts['any_mechanical']:3d}  ({100*counts['any_mechanical']/total:.0f}%)")
    print()
    print("  A mechanical assertion is one a conforming output satisfies without")
    print("  any domain knowledge. On an all-or-nothing task, failing one scores 0")
    print("  regardless of how good the analysis was.")
    print()

    expressible = sum(1 for _, labels, _, _, _ in per_task if set(labels) & {"path", "schema", "numfmt", "complete"})
    print(f"  Contract schema can express the mechanical assertions of {expressible}/{total} tasks")
    print(f"  ({100*expressible/total:.0f}%). It cannot express the domain assertions of any of them.")
    print()

    if detail:
        print("-" * 74)
        print(f"{'task':<44} {'reward':<8} {'tests':>5}  classes")
        print("-" * 74)
        for name, labels, npaths, ntests, reward in per_task:
            print(f"{name:<44} {reward:<8} {ntests:>5}  {','.join(labels) or '-'}")

    out = {
        "total_verifiers": total,
        "binary_reward": binary_tasks,
        "partial_reward": partial_tasks,
        "graded_reward": graded_tasks,
        "assertion_classes": {k: counts[k] for k in ("path", "schema", "numfmt", "complete", "any_mechanical")},
        "per_task": [
            {"task": n, "classes": l, "n_output_paths": p, "n_tests": t, "reward": r}
            for n, l, p, t, r in per_task
        ],
    }
    dest = os.environ.get("AUDIT_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "coverage_results.json")
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(f"[detail written to {dest}]")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sys.exit(analyse(args[0] if args else ".", "--detail" in sys.argv))
