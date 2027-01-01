#!/usr/bin/env python3
"""Shorten the quoted statements and error lines in exp_c.json for release. Usage: trim_exp_c.py FULL_JSON OUT_JSON"""
import json
import re
import sys

MAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\(?\d{3}\)?[ -]\d{3}-\d{4}")


def cut(x):
    if isinstance(x, str):
        x = PHONE.sub("<phone>", MAIL.sub("<email>", x))
        return x if len(x) <= 160 else x[:157] + "..."
    if isinstance(x, list):
        return [cut(v) for v in x]
    return {k: cut(v) for k, v in x.items()} if isinstance(x, dict) else x


d = json.load(open(sys.argv[1], encoding="utf-8"))
d.pop("all_trials", None)
d["rows"] = cut(d["rows"])
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as fh:
    json.dump(d, fh, indent=1)
