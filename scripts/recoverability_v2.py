#!/usr/bin/env python3
"""Contract recoverability, second version (round-1 review, M5).

Fixes three extraction artifacts in recoverability.py and adds a plain
substring baseline that involves no deriver at all:
  - asserted paths are stripped of surrounding whitespace (a flink-query
    jar path carried a trailing space);
  - alternative locations of one deliverable (the same file name under
    /app and /root, as in dialogue-parser) count once;
  - files the verifier itself writes (scratch backups, the output of a job
    the verifier runs) are not deliverables; they are listed explicitly in
    VERIFIER_WRITTEN with the line that writes them. Template files copied
    in by the Dockerfile and filled in place by the agent (powerlifting,
    dapt-intrusion-detection) stay in: the agent must produce them.
  - files shipped in environment/ under the name the verifier reads are
    dropped as inputs, also where the agent edits them in place. Those
    are listed in EDITED_IN_PLACE and added back in a sensitivity count.

For every task whose verifier names at least one output path it reports:
  verbatim  - every asserted full path appears in task.md
  basename  - every asserted file name appears in task.md
  deriver   - every asserted path is found by vendor/derive_contract.py
and writes per-path detail for hand checking.

Usage: python3 recoverability_v2.py SNAPSHOT_DIR RESULTS_DIR LABEL
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "vendor"))
import recoverability as rec  # noqa: E402
from derive_contract import derive  # noqa: E402

VERIFIER_WRITTEN = {
    # task: {path: reason}
    "adaptive-cruise-control": {
        "/root/tuning_backup.yaml": "test_outputs.py l.329: verifier backup copy",
        "/root/results_backup.csv": "test_outputs.py l.330: verifier backup copy",
    },
    "flink-query": {
        "/app/workspace/out.txt": "test_outputs.py l.39: verifier runs the job with --output",
    },
}

# shipped files the task tells the agent to edit and the verifier then reads
EDITED_IN_PLACE = {
    "flink-query": "/app/workspace/src/main/java/clusterdata/query/LongestSessionPerJob.java",
    "lean4-proof": "/app/workspace/solution.lean",
    "protein-expression-analysis": "/root/protein_expression.xlsx",
    "shock-analysis-demand": "/root/test_demand.xlsx",
    "suricata-custom-exfil": "/root/local.rules",
    "weighted-gdp-calc": "/root/gdp.xlsx",
}

COPY_RE = re.compile(r"^\s*(?:COPY|ADD)\s+(?:--\S+\s+)*(.+)$", re.M | re.I)


def docker_inputs(task_dir):
    names = set()
    df = os.path.join(task_dir, "environment", "Dockerfile")
    if not os.path.exists(df):
        return names
    for m in COPY_RE.finditer(open(df, encoding="utf-8", errors="replace").read()):
        parts = m.group(1).split()
        if len(parts) >= 2:
            dest = parts[-1].rstrip("/")
            names.add(dest.lower())
            names.add(os.path.basename(dest).lower())
    return names


def main(snap, res, label):
    tasks = os.path.join(snap, "tasks")
    rows = []
    inplace = {}
    for name in sorted(os.listdir(tasks)):
        tp = os.path.join(tasks, name, "task.md")
        vp = os.path.join(tasks, name, "verifier", "test_outputs.py")
        if not (os.path.exists(tp) and os.path.exists(vp)):
            continue
        task = open(tp, encoding="utf-8", errors="replace").read()
        tlow = task.lower()
        vtext = open(vp, encoding="utf-8", errors="replace").read()
        tdir = os.path.join(tasks, name)
        inputs = rec.environment_basenames(tdir)
        raw = {p.strip() for p in rec.verifier_paths(vtext)}
        asserted = {}
        if name in EDITED_IN_PLACE:
            p = EDITED_IN_PLACE[name]
            assert p in raw, (name, p)
            inplace[name] = {"file": p, "verbatim": p.lower() in tlow, "basename": os.path.basename(p).lower() in tlow}
        for p in sorted(raw):
            if os.path.basename(p).lower() in inputs or p.lower() in inputs:
                continue
            if p in VERIFIER_WRITTEN.get(name, {}):
                continue
            asserted.setdefault(os.path.basename(p).lower(), []).append(p)
        if not asserted:
            continue
        derived = {rec.norm(a["path"]) for a in derive(task)["artifacts"] if not a["path"].startswith("<")}
        dbase = {os.path.basename(d) for d in derived}
        paths = []
        for base, alts in asserted.items():
            paths.append({
                "file": base, "alternatives": alts,
                "verbatim": any(a.lower() in tlow for a in alts),
                "basename": base in tlow,
                "deriver": any(rec.norm(a) in derived for a in alts) or base in dbase,
            })
        rows.append({"task": name, "paths": paths})
    out = {"tasks": len(rows), "paths": sum(len(r["paths"]) for r in rows)}
    for k in ("verbatim", "basename", "deriver"):
        out[f"tasks_all_{k}"] = sum(all(p[k] for p in r["paths"]) for r in rows)
        out[f"paths_{k}"] = sum(p[k] for r in rows for p in r["paths"])
    named = {r["task"]: all(p["basename"] for p in r["paths"]) for r in rows}
    for t, d in inplace.items():
        named[t] = named.get(t, True) and d["basename"]
    out["with_files_edited_in_place"] = {
        "tasks": len(named), "tasks_all_basename": sum(named.values()),
        "paths": out["paths"] + len(inplace),
        "paths_basename": out["paths_basename"] + sum(d["basename"] for d in inplace.values()),
        "files": inplace}
    out["basename_misses"] = [(r["task"], p["alternatives"]) for r in rows for p in r["paths"] if not p["basename"]]
    out["deriver_misses"] = [(r["task"], p["alternatives"]) for r in rows for p in r["paths"] if not p["deriver"]]
    out["per_task"] = rows
    with open(os.path.join(res, f"recoverability_v2_{label}.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "per_task"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
