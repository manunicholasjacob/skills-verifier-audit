#!/usr/bin/env python3
"""Build the blind labelling sheet for the 31 fail-to-pass pairs.

Each item shows the April 2026 task instruction, the failing check(s) as they
fired in the no-skill trial, and the source of each failing test function from
the April verifier. Model, arm, existing labels and any suggestion are left
out, and items are shuffled with a fixed seed. The answer key (the rule-based
classification and the earlier model labels) goes to the repository, not to
the sheet folder.

Usage: python3 -I make_sheet31.py SKILLSBENCH_CLONE TRACE_JSON SHEET_DIR KEY_JSON
"""
import ast
import json
import os
import random
import subprocess
import sys

CLONE, TRACE, SHEET, KEY = sys.argv[1:5]
APRIL = "dd648c3"


def git_show(path):
    r = subprocess.run(["git", "-C", CLONE, "-c", "core.autocrlf=false", "show", f"{APRIL}:{path}"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else ""


def func_source(src, name):
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return ""
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name.split("::")[-1]:
            return ast.get_source_segment(src, n) or ""
    return ""


tr = json.load(open(TRACE, encoding="utf-8"))
rows = {(r["model"], r["arm"], r["task"]): r for r in tr["rows"]}
flips = [rows[(f["model"], "without", f["task"])] for f in tr["flip_rows"]]
rng = random.Random(20261226)
rng.shuffle(flips)
ids = rng.sample(range(100, 1000), len(flips))
key = {}
items = []
for iid, r in zip(ids, flips):
    task = r["task"]
    instr = git_show(f"tasks/{task}/instruction.md")
    vsrc = git_show(f"tasks/{task}/tests/test_outputs.py")
    blocks = []
    for f in r["fired"]:
        fn = func_source(vsrc, f["test"]) if vsrc else ""
        blocks.append(f"### Failing check: `{f['test'].split('::')[-1]}`\n\nStatement that failed:\n\n```\n{f['statement']}\n```\n\n"
                      f"Error shown:\n\n```\n" + "\n".join(f["error"]) + "\n```\n\n"
                      f"Test function (April 2026 verifier):\n\n```python\n{fn.strip() or '(source not found)'}\n```\n")
    items.append(f"## Item {iid}\n\nTask: `{task}`\n\n### Task instruction (as the agent saw it)\n\n````\n{instr.strip()}\n````\n\n" + "\n".join(blocks))
    key[str(iid)] = {"task": task, "rule_kind": r["kind"]}
with open(os.path.join(SHEET, "SHEET.md"), "w", encoding="utf-8", newline="\n") as fh:
    fh.write("# Labelling sheet: 31 items\n\nRead RULES.md first. Write your answers in answers.csv.\n\n" + "\n\n---\n\n".join(items) + "\n")
with open(os.path.join(SHEET, "answers.csv"), "w", encoding="utf-8", newline="\n") as fh:
    fh.write("item,check,stated,note\n" + "".join(f"{i},,,\n" for i in sorted(ids)))
json.dump(key, open(KEY, "w", encoding="utf-8", newline="\n"), indent=1, sort_keys=True)
print(len(items), "items")
