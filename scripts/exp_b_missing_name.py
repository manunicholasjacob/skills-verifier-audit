#!/usr/bin/env python3
"""Rule-based count: in how many failed trials, and in how many fail-to-pass
pairs, did a failing test fire on a missing output path or a missing key or
column name? Reads results/exp_b_trace.json (fired statements and errors).

Missing path: statement uses exists()/isfile(), or the error says a file does
not exist, was not found, or is missing (FileNotFoundError included).
Missing name: statement is `assert <literal or variable> in <container>` and
the error reports that the name is absent ("not found in", "not in", KeyError).

Usage: python3 -I exp_b_missing_name.py TRACE_JSON
"""
import json
import re
import sys

tr = json.load(open(sys.argv[1], encoding="utf-8"))
PATH_STMT = re.compile(r"\b(os\.path\.exists|os\.path\.isfile|\.exists\(\)|isfile\()")
PATH_ERR = re.compile(r"does not exist|not found at|No such file or directory|FileNotFoundError|Missing (output|file)", re.I)
NAME_STMT = re.compile(r"^assert\s+\S+\s+in\s+\S+")
NAME_ERR = re.compile(r"not found in|KeyError|is not in", re.I)


def fired_missing(f):
    e = " ".join(f["error"])
    path = bool(PATH_STMT.search(f["statement"]) or PATH_ERR.search(e))
    name = bool(NAME_STMT.search(f["statement"]) and NAME_ERR.search(e))
    return path, name


rows = tr["rows"]
flipset = {(r["model"], r["task"]) for r in tr["flip_rows"]}
out = {"failed": len(rows), "path": [], "name": [], "flips_path": 0, "flips_name": 0, "flips": len(flipset)}
for r in rows:
    p = any(fired_missing(f)[0] for f in r["fired"])
    n = any(fired_missing(f)[1] for f in r["fired"])
    key = f'{r["model"]}|{r["arm"]}|{r["task"]}|{r["kind"]}'
    if p:
        out["path"].append(key)
    if n:
        out["name"].append(key)
    if r["arm"] == "without" and (r["model"], r["task"]) in flipset:
        out["flips_path"] += p
        out["flips_name"] += n
print(json.dumps(out, indent=1))
