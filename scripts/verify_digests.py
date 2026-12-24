#!/usr/bin/env python3
"""Check that an extracted SkillsBench snapshot matches the content digests
pinned in the benchmark's own registry.json (docs/dataset-versioning.md).

task_digest = sha256 over regular files under the task directory, sorted by
POSIX relative path, updating with path_utf8 + b"\\x00" + sha256(bytes).digest().

Usage: python3 verify_digests.py SNAPSHOT_DIR REGISTRY_JSON VERSION
"""
import hashlib
import json
import os
import sys


def task_digest(task_dir):
    files = []
    for dp, dn, fn in os.walk(task_dir):
        for f in fn:
            full = os.path.join(dp, f)
            if os.path.isfile(full) and not os.path.islink(full):
                files.append(os.path.relpath(full, task_dir).replace(os.sep, "/"))
    h = hashlib.sha256()
    for rel in sorted(files):
        with open(os.path.join(task_dir, rel), "rb") as fh:
            h.update(rel.encode("utf-8") + b"\x00" + hashlib.sha256(fh.read()).digest())
    return "sha256:" + h.hexdigest()


def main(snap, registry, version):
    reg = [e for e in json.load(open(registry, encoding="utf-8")) if e["version"] == version][0]
    ok = bad = missing = 0
    for t in reg["tasks"]:
        d = os.path.join(snap, t["path"])
        if not os.path.isdir(d):
            missing += 1
            continue
        if task_digest(d) == t["digest"]:
            ok += 1
        else:
            bad += 1
            print("MISMATCH", t["name"])
    print(f"version {version}: {ok} match, {bad} mismatch, {missing} missing of {len(reg['tasks'])}")
    return 0 if bad == 0 and missing == 0 else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
