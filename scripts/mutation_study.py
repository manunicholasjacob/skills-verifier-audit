#!/usr/bin/env python3
"""Do realistic output mistakes get caught before the grader sees them?

Recoverability shows the contract can be derived. This shows the contract is
worth having. For each public SkillsBench task whose contract is derivable, it
builds an artifact that satisfies the contract, applies one realistic
agent-style mutation, and asks whether check_deliverable.py catches it.

The mutations are the mechanical failure modes the corpus analysis found the
verifiers assert on: wrong filename, key-name drift, wrapper objects, numeric
formatting, stray index columns, empty cells, dropped fields.

Each mutation is a case where the analysis was right and the artifact was
wrong. Under all-or-nothing grading every uncaught one scores zero.

Caveat: the mutations are synthesized from the failure taxonomy, not sampled
from recorded agent runs, so this measures detection coverage over that
taxonomy rather than real-world frequency.

Usage:
    python3 mutation_study.py /path/to/skillsbench [--detail]
"""

from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(HERE, "..", "vendor")
sys.path.insert(0, SKILL)

from derive_contract import derive  # noqa: E402

CHECKER = os.path.join(SKILL, "check_deliverable.py")


# ---------------------------------------------------------------- builders

def build_json(spec, path):
    """An artifact that satisfies the spec."""
    if spec.get("top_level") == "array" or spec.get("record_required_keys"):
        keys = spec.get("record_required_keys") or ["id", "value"]
        data = [{k: (i + 1 if k.lower() in ("id",) else f"v{i}") for k in keys}
                for i in range(3)]
    else:
        keys = spec.get("required_keys") or ["result"]
        data = {}
        for k in keys:
            want = (spec.get("key_types") or {}).get(k, "")
            if want in ("int", "integer"):
                data[k] = 1
            elif want in ("number", "num", "float"):
                data[k] = 1.5
            elif want in ("array", "list"):
                data[k] = [1, 2]
            elif want in ("object", "dict"):
                data[k] = {"a": 1}
            else:
                data[k] = "value"
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    return data


def build_csv(spec, path):
    cols = spec.get("required_columns") or ["id", "value"]
    rows = [[f"{c}{i}" if not c.lower().endswith(("days", "count", "value", "id"))
             else str(i + 1) for c in cols] for i in range(3)]
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        w.writerows(rows)
    return cols, rows


# ---------------------------------------------------------------- mutations

def mut_wrong_name(path, spec):
    """Written under a plausible neighbouring name."""
    base, ext = os.path.splitext(path)
    alt = base + "s" + ext if not base.endswith("s") else base[:-1] + ext
    os.rename(path, alt)
    return "written as %s" % os.path.basename(alt)


def mut_key_drift(path, spec):
    """snake_case emitted as camelCase."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)

    def camel(k):
        parts = k.split("_")
        return parts[0] + "".join(p.title() for p in parts[1:]) if len(parts) > 1 else k.title()

    if isinstance(data, list) and data and isinstance(data[0], dict):
        if not any("_" in k for k in data[0]):
            return None
        data = [{camel(k): v for k, v in rec.items()} for rec in data]
    elif isinstance(data, dict):
        if not any("_" in k for k in data):
            return None
        data = {camel(k): v for k, v in data.items()}
    else:
        return None
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    return "keys emitted in camelCase"


def mut_wrapper(path, spec):
    """A bare list wrapped in {"results": [...]} because it looked tidier."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        return None
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"results": data}, fh, indent=1)
    return "list wrapped in a results object"


def mut_drop_key(path, spec):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict) and len(data) > 1:
        k = sorted(data)[-1]
        data.pop(k)
    elif isinstance(data, list) and data and isinstance(data[0], dict) and len(data[0]) > 1:
        k = sorted(data[0])[-1]
        data = [{a: b for a, b in r.items() if a != k} for r in data]
    else:
        return None
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    return f"field '{k}' omitted"


def mut_index_column(path, spec):
    """pandas to_csv writing its index."""
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        return None
    rows[0] = [""] + rows[0]
    for i, r in enumerate(rows[1:]):
        rows[i + 1] = [str(i)] + r
    with open(path, "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows(rows)
    return "stray index column written"


def mut_rename_column(path, spec):
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows or len(rows[0]) < 1:
        return None
    old = rows[0][-1]
    rows[0][-1] = old.replace("_", "").title() or "Col"
    if rows[0][-1] == old:
        return None
    with open(path, "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows(rows)
    return f"column '{old}' renamed to '{rows[0][-1]}'"


def mut_empty_cells(path, spec):
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    if len(rows) < 2:
        return None
    rows[1][-1] = ""
    with open(path, "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows(rows)
    return "an empty cell in a required column"


def mut_scientific(path, spec):
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    if len(rows) < 2:
        return None
    changed = False
    for r in rows[1:]:
        for i, v in enumerate(r):
            try:
                float(v)
            except ValueError:
                continue
            r[i] = "1.5e3"
            changed = True
            break
        if changed:
            break
    if not changed:
        return None
    with open(path, "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows(rows)
    return "a value rendered in scientific notation"


def mut_missing(path, spec):
    os.remove(path)
    return "the file was never written"


JSON_MUTS = [mut_wrong_name, mut_key_drift, mut_wrapper, mut_drop_key, mut_missing]
CSV_MUTS = [mut_wrong_name, mut_index_column, mut_rename_column,
            mut_empty_cells, mut_scientific, mut_missing]


# ---------------------------------------------------------------- harness

def run_checker(contract_path):
    proc = subprocess.run([sys.executable, CHECKER, contract_path, "--quiet"],
                          capture_output=True, text=True)
    return proc.returncode != 0, proc.stdout


def main(root: str, detail: bool = False) -> int:
    tasks_dir = os.path.join(root, "tasks")
    if not os.path.isdir(tasks_dir):
        print(f"not a skillsbench checkout: {root}")
        return 2

    caught = missed = 0
    skipped = 0
    per_mut = {}
    rows = []
    # stratify by whether the task statement named the fields, which is what
    # recoverability.py measures. Detection cannot exceed what was declared.
    strat = {True: [0, 0], False: [0, 0]}

    for name in sorted(os.listdir(tasks_dir)):
        tp = os.path.join(tasks_dir, name, "task.md")
        if not os.path.exists(tp):
            continue
        contract = derive(open(tp, encoding="utf-8", errors="replace").read())
        contract.pop("_notes", None)
        arts = [a for a in contract["artifacts"] if not a["path"].startswith("<")]
        arts = [a for a in arts if a.get("format") in ("json", "csv", "tsv")]
        if not arts:
            continue
        # the contract exactly as the shipped deriver emits it, not a
        # study-only enhanced version
        spec = dict(arts[0])

        work = tempfile.mkdtemp(prefix="mut_")
        try:
            local = os.path.join(work, os.path.basename(spec["path"]))
            spec_local = dict(spec)
            spec_local["path"] = local

            if spec["format"] == "json":
                build_json(spec_local, local)
                muts = JSON_MUTS
            else:
                build_csv(spec_local, local)
                muts = CSV_MUTS

            cpath = os.path.join(work, "contract.json")
            with open(cpath, "w", encoding="utf-8") as fh:
                json.dump({"artifacts": [spec_local]}, fh)

            failed, _ = run_checker(cpath)
            if failed:
                skipped += 1
                rows.append((name, "-", "baseline artifact did not pass; skipped"))
                continue

            pristine = os.path.join(work, "pristine")
            shutil.copy(local, pristine)

            for mut in muts:
                shutil.copy(pristine, local)
                for stale in os.listdir(work):
                    fp = os.path.join(work, stale)
                    if os.path.isfile(fp) and fp not in (local, cpath, pristine):
                        os.remove(fp)
                try:
                    what = mut(local, spec_local)
                except Exception:
                    what = None
                if what is None:
                    continue
                failed, out = run_checker(cpath)
                declared = bool(spec_local.get("required_columns")
                                or spec_local.get("required_keys")
                                or spec_local.get("record_required_keys"))
                strat[declared][1] += 1
                strat[declared][0] += 1 if failed else 0
                key = mut.__name__
                hit, tot = per_mut.get(key, (0, 0))
                per_mut[key] = (hit + (1 if failed else 0), tot + 1)
                if failed:
                    caught += 1
                else:
                    missed += 1
                    rows.append((name, key, f"NOT CAUGHT: {what}"))
                if detail and failed:
                    rows.append((name, key, f"caught: {what}"))
        finally:
            shutil.rmtree(work, ignore_errors=True)

    total = caught + missed
    print("=" * 74)
    print("Mutation study: are realistic output mistakes caught before grading?")
    print("=" * 74)
    print()
    if not total:
        print("  no mutations were applied")
        return 1
    print(f"  mutations applied      {total}")
    print(f"  caught by the checker  {caught}  ({100*caught/total:.0f}%)")
    print(f"  not caught             {missed}  ({100*missed/total:.0f}%)")
    if skipped:
        print(f"  tasks skipped          {skipped}  (synthesized artifact did not satisfy its own contract)")
    print()
    print("  split by whether the task statement named the fields:")
    for declared, label in ((True, "fields named in the task"),
                            (False, "fields not named")):
        hit, tot = strat[declared]
        if tot:
            print(f"    {label:<40} {hit:>3}/{tot:<3} ({100*hit/tot:3.0f}%)")
    print()
    print("  by mutation:")
    label = {
        "mut_wrong_name": "written under a neighbouring filename",
        "mut_key_drift": "snake_case keys emitted as camelCase",
        "mut_wrapper": "bare list wrapped in an object",
        "mut_drop_key": "a required field omitted",
        "mut_index_column": "stray index column",
        "mut_rename_column": "a column renamed",
        "mut_empty_cells": "empty cell in a required column",
        "mut_scientific": "value in scientific notation",
        "mut_missing": "file never written",
    }
    for k in sorted(per_mut, key=lambda k: -per_mut[k][1]):
        hit, tot = per_mut[k]
        print(f"    {label.get(k, k):<40} {hit:>3}/{tot:<3} ({100*hit/tot:3.0f}%)")
    print()

    if rows and (detail or missed):
        print("-" * 74)
        for r in rows[:40 if detail else 20]:
            print(f"  {r[0]:<38} {r[1]:<18} {r[2]}")
        print()

    dest = os.environ.get("AUDIT_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "mutation_results.json")
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump({"applied": total, "caught": caught, "missed": missed,
                   "by_fields_declared": {"declared": strat[True], "undeclared": strat[False]},
                   "skipped_tasks": skipped,
                   "by_mutation": {k: {"caught": v[0], "applied": v[1]}
                                   for k, v in per_mut.items()}}, fh, indent=2)
    print(f"[detail written to {dest}]")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sys.exit(main(args[0] if args else ".", "--detail" in sys.argv))
