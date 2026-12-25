#!/usr/bin/env python3
"""Experiment B: per-test CTRF reanalysis of public SkillsBench trials.
Pre-registered in PREREG_B.md; the test tags (results/test_tags_v1.1.json)
were frozen and committed before this script read any trial.

The trial folder is untrusted data: run with `python -I`, keep this script
outside the data folder, and pass the folder as an argument. Only JSON and
reward.txt are read; nothing in the data folder is executed.

Usage: python3 -I exp_b_ctrf.py DATA_DIR TAGS_JSON OUT_JSON
DATA_DIR is the root holding jobs/<job>/<run>/<task>__<id>/...
"""
import json
import os
import random
import sys

SEED = 20261226
B = 2000


def norm_test(name):
    # CTRF names look like "test_outputs.py::TestClass::test_x" or "test_x[param]"
    name = name.split("::", 1)[1] if "::" in name else name
    return name.split("[", 1)[0]


def read_trials(root):
    trials = []
    jobs = os.path.join(root, "jobs")
    for job in sorted(os.listdir(jobs)):
        model, arm = job.split("-", 1)[0], ("with" if "-with-skills" in job else "without")
        for run in sorted(os.listdir(os.path.join(jobs, job))):
            rdir = os.path.join(jobs, job, run)
            if not os.path.isdir(rdir):
                continue
            for trial in sorted(os.listdir(rdir)):
                tdir = os.path.join(rdir, trial)
                if not os.path.isdir(tdir):
                    continue
                ctrf = os.path.join(tdir, "verifier", "ctrf.json")
                rew = os.path.join(tdir, "verifier", "reward.txt")
                rec = {"job": job, "model": model, "arm": arm, "task": trial.split("__", 1)[0],
                       "has_ctrf": os.path.exists(ctrf), "reward": None, "tests": None}
                if os.path.exists(rew):
                    try:
                        rec["reward"] = float(open(rew, encoding="utf-8").read().strip() or "nan")
                    except ValueError:
                        rec["reward"] = None
                if rec["has_ctrf"]:
                    try:
                        d = json.load(open(ctrf, encoding="utf-8"))
                        rec["tests"] = [(norm_test(t.get("name", "")), t.get("status", ""))
                                        for t in d.get("results", {}).get("tests", [])]
                    except (ValueError, AttributeError):
                        rec["tests"] = None
                trials.append(rec)
    return trials


def tag_of(tags, task, test):
    t = tags.get(task, {})
    if test in t:
        return t[test]
    hits = [v for k, v in t.items() if k.split("::")[-1] == test]
    return hits[0] if len(hits) == 1 else None


def classify(trial, tags, mixed_as):
    """contract_only / domain / unmatched / passed, for one trial."""
    if trial["tests"] is None:
        return "no_ctrf"
    failing = [n for n, s in trial["tests"] if s not in ("passed", "skipped")]
    if not failing:
        return "passed" if (trial["reward"] is None or trial["reward"] >= 1) else "no_failing_tests"
    labels = [tag_of(tags, trial["task"], n) for n in failing]
    if any(lab is None for lab in labels):
        return "unmatched"
    labels = [mixed_as if lab == "mixed" else lab for lab in labels]
    return "contract_only" if all(lab == "contract" for lab in labels) else "domain"


def boot(clusters):
    rng = random.Random(SEED)
    m = len(clusters)
    if not m:
        return None
    st = []
    for _ in range(B):
        k = n = 0
        for _ in range(m):
            a, b = clusters[rng.randrange(m)]
            k += a
            n += b
        st.append(k / n if n else 0.0)
    st.sort()
    return [round(st[int(0.025 * B)], 4), round(st[int(0.975 * B) - 1], 4)]


def share(rows, pred):
    by = {}
    for r in rows:
        k, n = by.get(r["task"], (0, 0))
        by[r["task"]] = (k + pred(r), n + 1)
    k = sum(a for a, _ in by.values())
    n = sum(b for _, b in by.values())
    return {"k": k, "n": n, "p": round(k / n, 4) if n else None, "cluster_boot95": boot(list(by.values())),
            "n_tasks": len(by)}


def main(root, tags_path, out):
    tags = json.load(open(tags_path, encoding="utf-8"))["tags"]
    trials = read_trials(root)
    res = {"n_trials": len(trials), "n_with_ctrf": sum(t["has_ctrf"] for t in trials)}
    for mixed_as, label in (("domain", "primary_mixed_as_domain"), ("contract", "sensitivity_mixed_as_contract")):
        for t in trials:
            t["cls"] = classify(t, tags, mixed_as)
        part = {"class_counts": {}}
        for t in trials:
            key = f'{t["model"]}|{t["arm"]}|{t["cls"]}'
            part["class_counts"][key] = part["class_counts"].get(key, 0) + 1
        failed = [t for t in trials if t["cls"] in ("contract_only", "domain")]
        for arm in ("without", "with"):
            rows = [t for t in failed if t["arm"] == arm]
            part[f"contract_only_share_failed_{arm}"] = share(rows, lambda r: r["cls"] == "contract_only")
        # paired flips: same model and task, no-skill trial failed, with-skill trial passed
        idx = {(t["model"], t["arm"], t["task"]): t for t in trials if t["cls"] != "no_ctrf"}
        flips = []
        for (model, arm, task), t in idx.items():
            if arm != "without" or t["cls"] not in ("contract_only", "domain"):
                continue
            w = idx.get((model, "with", task))
            if w is not None and w["cls"] == "passed":
                flips.append(t)
        part["flips"] = share(flips, lambda r: r["cls"] == "contract_only")
        res[label] = part
    unmatched = sum(1 for t in trials if t.get("cls") == "unmatched")
    res["unmatched_trials"] = unmatched
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
