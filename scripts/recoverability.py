#!/usr/bin/env python3
"""How much of the graded output contract is recoverable from the task statement?

A skill can only prevent a mechanical failure if the requirement was stated
where the agent could see it. This measures that directly: for every public
SkillsBench task, derive a contract from `task.md` alone, then compare it
against the output paths the task's verifier actually asserts.

Reports recall (asserted paths the deriver found), precision (derived paths the
verifier cares about), and the tasks where the contract is not recoverable at
all, which bound how much any skill of this kind can do.

Usage:
    python3 recoverability.py /path/to/skillsbench [--detail]
"""

from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "vendor"))

from derive_contract import derive  # noqa: E402

VERIFIER_PATH = re.compile(r"""['"]((?:/root|/app)/[^'"]+)['"]""")
NOISE = re.compile(r"(logs/verifier|reward\.txt|__pycache__|/verifier/|ground_truth)")


def verifier_paths(text: str):
    out = set()
    for p in VERIFIER_PATH.findall(text):
        if NOISE.search(p):
            continue
        if "." not in os.path.basename(p):
            continue  # a bare directory, not a named artifact
        if "*" in p or "{" in p:
            continue  # a glob or format placeholder the verifier builds itself
        out.add(p)
    return out


def environment_basenames(task_dir: str):
    """Files shipped with the task are inputs, not deliverables.

    A verifier reads inputs to recompute ground truth and reads outputs to
    check them, and both appear as string literals. Anything present in
    environment/ was given to the agent, so it cannot be part of what the
    agent was asked to produce.
    """
    names = set()
    env = os.path.join(task_dir, "environment")
    for dirpath, dirnames, filenames in os.walk(env):
        dirnames[:] = [d for d in dirnames if d != "skills"]
        for fn in filenames:
            rel = os.path.relpath(os.path.join(dirpath, fn), env).replace(os.sep, "/")
            names.add(fn.lower())
            # the location an input actually occupies at run time
            names.add(f"/root/{rel}".lower())
            names.add(f"/app/{rel}".lower())
    return names


def norm(p: str) -> str:
    return p.rstrip("/").lower()


def main(root: str, detail: bool = False) -> int:
    tasks_dir = os.path.join(root, "tasks")
    if not os.path.isdir(tasks_dir):
        print(f"not a skillsbench checkout: {root}")
        return 2

    rows = []
    tot_assert = tot_found = tot_derived = 0
    tot_found_any = 0
    false_positive = 0
    no_output_assert = 0
    fully = partly = missed = 0

    for name in sorted(os.listdir(tasks_dir)):
        tpath = os.path.join(tasks_dir, name, "task.md")
        vpath = os.path.join(tasks_dir, name, "verifier", "test_outputs.py")
        if not (os.path.exists(tpath) and os.path.exists(vpath)):
            continue
        task = open(tpath, encoding="utf-8", errors="replace").read()
        vtext = open(vpath, encoding="utf-8", errors="replace").read()

        env_names = environment_basenames(os.path.join(tasks_dir, name))
        asserted = {norm(p) for p in verifier_paths(vtext)
                    if os.path.basename(p).lower() not in env_names}
        derived_full = derive(task)
        derived = {norm(a["path"]) for a in derived_full["artifacts"]
                   if not a["path"].startswith("<")}
        offered = derived

        if not asserted:
            no_output_assert += 1
            rows.append((name, 0, 0, len(derived), "verifier asserts no output path"))
            continue

        def matches(pool):
            return {p for p in asserted if p in pool or
                    any(os.path.basename(p) == os.path.basename(d) for d in pool)}
        hit = matches(derived)
        hit_any = matches(offered)
        tot_assert += len(asserted)
        tot_found += len(hit)
        tot_found_any += len(hit_any)
        tot_derived += len(derived)
        # A derived path that ships with the task is an input the deriver
        # mistook for a deliverable. That is the honest precision failure.
        # Match the full run-time path, not the basename: an output may
        # legitimately reuse an input's filename in a different directory
        # (paper-anonymizer writes /root/redacted/paper1.pdf from paper1.pdf).
        false_positive += sum(1 for d in derived if d in env_names)

        if len(hit) == len(asserted):
            fully += 1
            status = "all recovered"
        elif hit:
            partly += 1
            status = f"missed {sorted(asserted - hit)[:3]}"
        else:
            missed += 1
            status = f"none recovered (asserted {sorted(asserted)[:3]})"
        rows.append((name, len(asserted), len(hit), len(derived), status))

    graded = fully + partly + missed
    print("=" * 76)
    print(f"Contract recoverability from the task statement ({graded} tasks with asserted outputs)")
    print("=" * 76)
    print()
    print(f"  tasks where every asserted path was recovered   {fully:3d}  ({100*fully/graded:.0f}%)")
    print(f"  tasks where some were recovered                 {partly:3d}  ({100*partly/graded:.0f}%)")
    print(f"  tasks where none were recovered                 {missed:3d}  ({100*missed/graded:.0f}%)")
    print()
    print(f"  path recall, asserted tier                      {tot_found}/{tot_assert}"
          f"  ({100*tot_found/tot_assert:.0f}%)")
    print(f"  paths derived in total                          {tot_derived}")
    if tot_derived:
        print(f"  of those, inputs misread as deliverables       {false_positive}"
              f"  ({100*false_positive/tot_derived:.0f}%)")
    print(f"  tasks whose verifier asserts no output path     {no_output_assert}")
    print()
    print("  Recall bounds what a contract skill can do. Where the path is not")
    print("  stated in the task, no amount of output discipline recovers it, and")
    print("  the agent has to infer it from the surrounding wording.")
    print()

    if detail:
        print("-" * 76)
        print(f"{'task':<44} {'asrt':>4} {'hit':>4} {'drv':>4}  status")
        print("-" * 76)
        for name, a, h, d, s in rows:
            print(f"{name:<44} {a:>4} {h:>4} {d:>4}  {s}")

    dest = os.environ.get("AUDIT_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "recoverability_results.json")
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump({
            "tasks_with_asserted_outputs": graded,
            "fully_recovered": fully, "partly_recovered": partly, "not_recovered": missed,
            "path_recall": {"found": tot_found, "asserted": tot_assert},
            "path_recall_incl_review": {"found": tot_found_any, "asserted": tot_assert},
            "paths_derived": tot_derived,
            "inputs_misread_as_outputs": false_positive,
            "verifiers_without_output_paths": no_output_assert,
            "per_task": [{"task": n, "asserted": a, "recovered": h,
                          "derived": d, "status": s} for n, a, h, d, s in rows],
        }, fh, indent=2)
    print(f"[detail written to {dest}]")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sys.exit(main(args[0] if args else ".", "--detail" in sys.argv))
