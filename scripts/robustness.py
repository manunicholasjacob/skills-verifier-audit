#!/usr/bin/env python3
"""Confidence intervals and robustness checks for the SkillsBench verifier audit.

Reads one SkillsBench snapshot (v1.1 layout: tasks/<name>/task.md and
tasks/<name>/verifier/) and the three result files the audit scripts wrote
for it, then reports:

  R1  Wilson 95% intervals for every headline proportion
  R2  an independent reward-type classifier (every write to reward.txt is
      parsed; binary = every value written is the literal 0 or 1), and its
      agreement with coverage_analysis.py
  R3  leave-one-pattern-out sensitivity of the assertion-class counts
  R4  recoverability under three alternative matching rules
  R5  task-clustered bootstrap intervals for path recall and mutation catch
      rate (paths and mutations are nested in tasks, so a plain binomial
      interval is too narrow)
  R6  leave-one-mutation-type-out range of the catch rate

Standard library only. Fixed seed. Writes robustness_<label>.json.

Usage:
    python3 robustness.py SNAPSHOT_DIR RESULTS_DIR LABEL
"""

from __future__ import annotations

import csv
import io
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "vendor"))

import coverage_analysis as cov  # noqa: E402
import mutation_study as mut  # noqa: E402
import recoverability as rec  # noqa: E402
from derive_contract import derive  # noqa: E402

SEED = 20261224
B = 2000


# ------------------------------------------------------------------ stats

def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def cluster_boot(clusters: list[tuple[int, int]], b: int = B, seed: int = SEED):
    """Percentile bootstrap of sum(k)/sum(n), resampling clusters."""
    rng = random.Random(seed)
    m = len(clusters)
    stats = []
    for _ in range(b):
        k = n = 0
        for _ in range(m):
            ck, cn = clusters[rng.randrange(m)]
            k += ck
            n += cn
        stats.append(k / n if n else 0.0)
    stats.sort()
    return (stats[int(0.025 * b)], stats[int(0.975 * b) - 1])


def fmt(k, n):
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "p": round(k / n, 4), "wilson95": [round(lo, 4), round(hi, 4)]}


# ------------------------------------------------------------------ R2

WRITE_RE = re.compile(r"echo\s+(\S+)\s*>>?\s*\S*reward\.txt")
PY_WRITE_RE = re.compile(r"reward\.txt")


def reward_type_independent(sh: str, py: str) -> str:
    """Classify by what is written to reward.txt, not by keyword."""
    # a verifier that writes reward.txt from Python computes a score itself
    if PY_WRITE_RE.search(py):
        return "non-binary"
    values = WRITE_RE.findall(sh)
    if values:
        lits = {v.strip("'\"") for v in values}
        if lits <= {"0", "1"}:
            return "binary"
        return "non-binary"
    if "reward" in sh:
        return "non-binary"
    return "unknown"


# ------------------------------------------------------------------ R4

BROAD_PATH = re.compile(r"(/(?:root|app|output|outputs|workspace|home|tmp|data)/[\w./-]+\.\w{1,5})\b")


def broad_paths(text: str) -> set[str]:
    out = set()
    for p in BROAD_PATH.findall(text):
        if rec.NOISE.search(p):
            continue
        out.add(p)
    return out


def recover(tasks_dir, extractor, exclude_env=True, basename_match=True):
    fully = graded = found = asserted_total = 0
    clusters = []
    for name in sorted(os.listdir(tasks_dir)):
        tp = os.path.join(tasks_dir, name, "task.md")
        vp = os.path.join(tasks_dir, name, "verifier", "test_outputs.py")
        if not (os.path.exists(tp) and os.path.exists(vp)):
            continue
        task = open(tp, encoding="utf-8", errors="replace").read()
        vtext = open(vp, encoding="utf-8", errors="replace").read()
        env = rec.environment_basenames(os.path.join(tasks_dir, name)) if exclude_env else set()
        asserted = {rec.norm(p) for p in extractor(vtext)
                    if os.path.basename(p).lower() not in env}
        if not asserted:
            continue
        derived = {rec.norm(a["path"]) for a in derive(task)["artifacts"]
                   if not a["path"].startswith("<")}
        if basename_match:
            hit = {p for p in asserted if p in derived or
                   any(os.path.basename(p) == os.path.basename(d) for d in derived)}
        else:
            hit = {p for p in asserted if p in derived}
        graded += 1
        fully += len(hit) == len(asserted)
        found += len(hit)
        asserted_total += len(asserted)
        clusters.append((len(hit), len(asserted)))
    return {"tasks": fmt(fully, graded), "path_recall": fmt(found, asserted_total),
            "path_recall_cluster_boot95": [round(x, 4) for x in cluster_boot(clusters)] if clusters else None}


# ------------------------------------------------------------------ R5/R6 mutation per task

def mutation_per_task(tasks_dir):
    """Re-run the mutation study, keeping the task and mutation of every trial."""
    trials = []
    for name in sorted(os.listdir(tasks_dir)):
        tp = os.path.join(tasks_dir, name, "task.md")
        if not os.path.exists(tp):
            continue
        contract = derive(open(tp, encoding="utf-8", errors="replace").read())
        arts = [a for a in contract["artifacts"] if not a["path"].startswith("<")
                and a.get("format") in ("json", "csv", "tsv")]
        if not arts:
            continue
        spec = dict(arts[0])
        work = tempfile.mkdtemp(prefix="rob_")
        try:
            local = os.path.join(work, os.path.basename(spec["path"]))
            spec_local = dict(spec, path=local)
            if spec["format"] == "json":
                mut.build_json(spec_local, local)
                muts = mut.JSON_MUTS
            else:
                mut.build_csv(spec_local, local)
                muts = mut.CSV_MUTS
            cpath = os.path.join(work, "contract.json")
            with open(cpath, "w", encoding="utf-8") as fh:
                json.dump({"artifacts": [spec_local]}, fh)
            if mut.run_checker(cpath)[0]:
                continue
            pristine = os.path.join(work, "pristine")
            shutil.copy(local, pristine)
            declared = bool(spec_local.get("required_columns") or spec_local.get("required_keys")
                            or spec_local.get("record_required_keys"))
            for m in muts:
                shutil.copy(pristine, local)
                for stale in os.listdir(work):
                    fp = os.path.join(work, stale)
                    if os.path.isfile(fp) and fp not in (local, cpath, pristine):
                        os.remove(fp)
                try:
                    what = m(local, spec_local)
                except Exception:
                    what = None
                if what is None:
                    continue
                caught = mut.run_checker(cpath)[0]
                trials.append({"task": name, "mutation": m.__name__,
                               "declared": declared, "caught": bool(caught)})
        finally:
            shutil.rmtree(work, ignore_errors=True)
    return trials


def clusters_of(trials):
    by = {}
    for t in trials:
        k, n = by.get(t["task"], (0, 0))
        by[t["task"]] = (k + t["caught"], n + 1)
    return list(by.values())


# ------------------------------------------------------------------ main

def main(snap, results, label):
    tasks_dir = os.path.join(snap, "tasks")
    covj = json.load(open(os.path.join(results, f"coverage_analysis_{label}.json")))
    recj = json.load(open(os.path.join(results, f"recoverability_{label}.json")))
    out = {"snapshot": snap, "label": label, "seed": SEED, "bootstrap_reps": B}

    n = covj["total_verifiers"]
    out["R1"] = {
        "all_or_nothing": fmt(covj["binary_reward"], n),
        "any_mechanical": fmt(covj["assertion_classes"]["any_mechanical"], n),
        **{f"class_{c}": fmt(covj["assertion_classes"][c], n)
           for c in ("path", "schema", "numfmt", "complete")},
        "fully_recovered": fmt(recj["fully_recovered"], recj["tasks_with_asserted_outputs"]),
        "path_recall": fmt(recj["path_recall"]["found"], recj["path_recall"]["asserted"]),
        "inputs_misread": fmt(recj["inputs_misread_as_outputs"], recj["paths_derived"]),
    }

    # R2 independent reward classifier
    primary = {t["task"]: t["reward"] for t in covj["per_task"]}
    agree = 0
    rows = []
    indep_binary = 0
    for name in sorted(primary):
        vd = os.path.join(tasks_dir, name, "verifier")
        sh = open(os.path.join(vd, "test.sh"), encoding="utf-8", errors="replace").read() \
            if os.path.exists(os.path.join(vd, "test.sh")) else ""
        # every Python file in the verifier, not only test_outputs.py, so a
        # helper script that writes the reward is seen
        py = "\n".join(open(os.path.join(vd, f), encoding="utf-8", errors="replace").read()
                       for f in sorted(os.listdir(vd)) if f.endswith(".py"))
        ind = reward_type_independent(sh, py)
        indep_binary += ind == "binary"
        same = (ind == "binary") == (primary[name] == "binary")
        agree += same
        if not same or primary[name] != "binary":
            rows.append({"task": name, "primary": primary[name], "independent": ind})
    out["R2"] = {"independent_binary": fmt(indep_binary, n),
                 "agreement_with_primary": f"{agree}/{n}", "non_binary_or_disagreeing": rows}

    # R3 leave-one-pattern-out
    texts = {}
    for name in primary:
        texts[name] = open(os.path.join(tasks_dir, name, "verifier", "test_outputs.py"),
                           encoding="utf-8", errors="replace").read()
    r3 = {}
    for label_c, pats in cov.SIGNALS.items():
        full = sum(1 for t in texts.values() if any(re.search(p, t) for p in pats))
        drops = []
        for i in range(len(pats)):
            rest = pats[:i] + pats[i + 1:]
            drops.append(sum(1 for t in texts.values() if any(re.search(p, t) for p in rest)))
        r3[label_c] = {"full": full, "min_after_dropping_one_pattern": min(drops),
                       "max_after_dropping_one_pattern": max(drops)}
    mech = {c for c in cov.SIGNALS}
    any_mech_drop_class = {}
    for c in mech:
        keep = mech - {c}
        any_mech_drop_class[c] = sum(1 for t in texts.values()
                                     if any(re.search(p, t) for k in keep for p in cov.SIGNALS[k]))
    r3["any_mechanical_if_one_class_removed"] = any_mech_drop_class
    out["R3"] = r3

    # R4 recoverability matching rules
    out["R4"] = {
        "primary": recover(tasks_dir, rec.verifier_paths),
        "exact_full_path_only": recover(tasks_dir, rec.verifier_paths, basename_match=False),
        "no_environment_exclusion": recover(tasks_dir, rec.verifier_paths, exclude_env=False),
        "broad_path_extractor": recover(tasks_dir, broad_paths),
    }

    # R5/R6 mutation
    trials = mutation_per_task(tasks_dir)
    k = sum(t["caught"] for t in trials)
    dec = [t for t in trials if t["declared"]]
    und = [t for t in trials if not t["declared"]]
    r5 = {
        "all": {**fmt(k, len(trials)),
                "cluster_boot95": [round(x, 4) for x in cluster_boot(clusters_of(trials))],
                "n_tasks": len(clusters_of(trials))},
        "declared": {**fmt(sum(t["caught"] for t in dec), len(dec)),
                     "cluster_boot95": [round(x, 4) for x in cluster_boot(clusters_of(dec))],
                     "n_tasks": len(clusters_of(dec))},
        "undeclared": {**fmt(sum(t["caught"] for t in und), len(und)),
                       "cluster_boot95": [round(x, 4) for x in cluster_boot(clusters_of(und))],
                       "n_tasks": len(clusters_of(und))},
    }
    # difference declared minus undeclared, task-clustered bootstrap
    rng = random.Random(SEED + 1)
    cd, cu = clusters_of(dec), clusters_of(und)
    diffs = []
    for _ in range(B):
        sd = [cd[rng.randrange(len(cd))] for _ in cd]
        su = [cu[rng.randrange(len(cu))] for _ in cu]
        diffs.append(sum(a for a, _ in sd) / sum(b for _, b in sd)
                     - sum(a for a, _ in su) / sum(b for _, b in su))
    diffs.sort()
    r5["declared_minus_undeclared_cluster_boot95"] = [round(diffs[int(0.025 * B)], 4),
                                                       round(diffs[int(0.975 * B) - 1], 4)]
    out["R5"] = r5
    mtypes = sorted({t["mutation"] for t in trials})
    loo = {}
    for m in mtypes:
        rest = [t for t in trials if t["mutation"] != m]
        loo[m] = round(sum(t["caught"] for t in rest) / len(rest), 4)
    # file-level mutations (missing, misnamed) are caught by construction once a
    # path is known; report the rate on content-level mutations alone
    content = [t for t in trials if t["mutation"] not in ("mut_missing", "mut_wrong_name")]
    # content-level mutations by arm (round-1 review, M3): file-level
    # mutations are caught by construction once the deriver has a path
    by_arm = {}
    for arm, rows in (("declared", dec), ("undeclared", und)):
        c = [t for t in rows if t["mutation"] not in ("mut_missing", "mut_wrong_name")]
        f = [t for t in rows if t["mutation"] in ("mut_missing", "mut_wrong_name")]
        by_type = {}
        for t in rows:
            k, n_ = by_type.get(t["mutation"], (0, 0))
            by_type[t["mutation"]] = (k + t["caught"], n_ + 1)
        by_arm[arm] = {
            "content": {**fmt(sum(t["caught"] for t in c), len(c)),
                        "cluster_boot95": [round(x, 4) for x in cluster_boot(clusters_of(c))],
                        "n_tasks": len(clusters_of(c))},
            "file": {"k": sum(t["caught"] for t in f), "n": len(f)},
            "by_type": {m: {"caught": v[0], "applied": v[1]} for m, v in sorted(by_type.items())},
        }
    out["R5b_content_by_arm"] = by_arm
    out["R6"] = {"leave_one_mutation_type_out": loo,
                 "min": min(loo.values()), "max": max(loo.values()),
                 "content_level_only": fmt(sum(t["caught"] for t in content), len(content))}
    out["mutation_trials"] = trials

    dest = os.path.join(results, f"robustness_{label}.json")
    with open(dest, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=2)
    slim = {k: v for k, v in out.items() if k != "mutation_trials"}
    print(json.dumps(slim, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
