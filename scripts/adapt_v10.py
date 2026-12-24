#!/usr/bin/env python3
"""Lay out a SkillsBench v1.0 snapshot (instruction.md + tests/) in the v1.1
shape (task.md + verifier/) so the same audit scripts can read it.

Copies only what the audit reads: the instruction text, the verifier
directory, and the environment/ file names (needed to tell inputs from
deliverables). No file content is changed.

Usage: python3 adapt_v10.py SNAPSHOT_V10 OUT_DIR
"""
import os
import shutil
import sys


def main(src, out):
    st, ot = os.path.join(src, "tasks"), os.path.join(out, "tasks")
    for name in sorted(os.listdir(st)):
        s, o = os.path.join(st, name), os.path.join(ot, name)
        os.makedirs(o, exist_ok=True)
        if os.path.exists(os.path.join(s, "instruction.md")):
            shutil.copyfile(os.path.join(s, "instruction.md"), os.path.join(o, "task.md"))
        if os.path.isdir(os.path.join(s, "tests")):
            shutil.copytree(os.path.join(s, "tests"), os.path.join(o, "verifier"), dirs_exist_ok=True)
        if os.path.isdir(os.path.join(s, "environment")):
            shutil.copytree(os.path.join(s, "environment"), os.path.join(o, "environment"), dirs_exist_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
