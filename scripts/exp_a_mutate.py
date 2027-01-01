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


def mut_values(path, spec):
    """Content control (PREREG_A, Amendment 2): every number times 1.1."""
    import csv
    import json

    def up(x):
        if isinstance(x, bool) or not isinstance(x, (int, float)):
            return x
        if isinstance(x, float):
            return x * 1.1 if x else 0.1
        y = round(x * 1.1)
        return y if y != x else x + 1

    def walk(o):
        if isinstance(o, dict):
            return {k: walk(v) for k, v in o.items()}
        if isinstance(o, list):
            return [walk(v) for v in o]
        return up(o)

    def cell(s):
        for f in (int, float):
            try:
                return str(up(f(s)))
            except ValueError:
                pass
        return s

    if path.endswith(".json"):
        old = json.load(open(path, encoding="utf-8"))
        new = walk(old)
        if new == old:
            return None
        json.dump(new, open(path, "w", encoding="utf-8"), indent=2)
        return "values"
    delim = "\t" if path.endswith(".tsv") else ","
    rows = list(csv.reader(open(path, encoding="utf-8", newline=""), delimiter=delim))
    new = rows[:1] + [[cell(c) for c in r] for r in rows[1:]]
    if new == rows:
        return None
    csv.writer(open(path, "w", encoding="utf-8", newline=""), delimiter=delim).writerows(new)
    return "values"


def _rows(path):
    import csv
    with open(path, encoding="utf-8", newline="") as fh:
        text = fh.read()
    delim = "\t" if path.endswith(".tsv") else ","
    end = "\r\n" if "\r\n" in text else "\n"
    return list(csv.reader(text.splitlines(True), delimiter=delim)), delim, end


def _save(path, rows, delim, end):
    import csv
    with open(path, "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh, delimiter=delim, lineterminator=end).writerows(rows)


def _json(path, fn):
    import json
    with open(path, encoding="utf-8") as fh:
        old = json.load(fh)
    new = fn(old)
    if new is None:
        return None
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(new, fh, indent=1)
    return "done"


def mut_same(path, spec):
    """Control: parse and write the file again with nothing changed."""
    if path.endswith(".json"):
        return _json(path, lambda d: d)
    _save(path, *_rows(path))
    return "same"


def mut_wrap(path, spec):
    """The whole JSON value, list or object, inside {"results": ...}."""
    return _json(path, lambda d: {"results": d})


def mut_number_strings(path, spec):
    """Every JSON number written as a string with the same digits."""
    import json

    def walk(o):
        if isinstance(o, dict):
            return {k: walk(v) for k, v in o.items()}
        if isinstance(o, list):
            return [walk(v) for v in o]
        return json.dumps(o) if isinstance(o, (int, float)) and not isinstance(o, bool) else o

    return _json(path, lambda d: None if walk(d) == d else walk(d))


def mut_scientific_same(path, spec):
    """Every non-integer number of a table in scientific notation, value kept."""
    rows, delim, end = _rows(path)
    n = 0
    for r in rows[1:]:
        for i, v in enumerate(r):
            try:
                x = float(v)
                int(v)
            except ValueError:
                try:
                    x = float(v)
                except ValueError:
                    continue
                if x == x and abs(x) != float("inf"):
                    for k in range(18):
                        s = f"{x:.{k}e}"
                        if float(s) == x:
                            break
                    r[i] = s
                    n += 1
    if not n:
        return None
    _save(path, rows, delim, end)
    return "scientific"


def mut_index_column(path, spec):
    rows, delim, end = _rows(path)
    if not rows:
        return None
    _save(path, [[""] + rows[0]] + [[str(i)] + r for i, r in enumerate(rows[1:])], delim, end)
    return "index"


def mut_rename_column(path, spec):
    rows, delim, end = _rows(path)
    if not rows or not rows[0]:
        return None
    old = rows[0][-1]
    rows[0][-1] = old.replace("_", "").title() or "Col"
    if rows[0][-1] == old:
        return None
    _save(path, rows, delim, end)
    return "renamed"


def mut_empty_cells(path, spec):
    rows, delim, end = _rows(path)
    if len(rows) < 2:
        return None
    rows[1][-1] = ""
    _save(path, rows, delim, end)
    return "emptied"


FORM = {"json": ["mut_wrong_name", "mut_key_drift", "mut_wrap", "mut_number_strings"],
        "csv": ["mut_wrong_name", "mut_index_column", "mut_rename_column", "mut_scientific_same"]}
OTHER = {"json": ["mut_same", "mut_missing", "mut_drop_key", "mut_values"],
         "csv": ["mut_same", "mut_missing", "mut_empty_cells", "mut_values"]}


def main(task_dir, path, name):
    contract = derive(open(os.path.join(task_dir, "task.md"), encoding="utf-8", errors="replace").read())
    arts = [a for a in contract["artifacts"] if not a["path"].startswith("<")
            and a.get("format") in ("json", "csv", "tsv")]
    same = [a for a in arts if os.path.basename(a["path"]) == os.path.basename(path)]
    spec = dict(same[0], path=path) if same else {"path": path}
    fn = globals().get(name) or getattr(ms, name)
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
    if sys.argv[1] == "--list":  # mutations for this file type, form-only first
        ft = "json" if sys.argv[2].endswith(".json") else "csv"
        print(" ".join(FORM[ft] + OTHER[ft]))
        sys.exit(0)
    sys.exit(main(*sys.argv[1:4]))
