#!/usr/bin/env python3
"""Independent recount of Experiment C, written from PREREG_C.md only.

Shares no code with the repository's own Experiment C script. The frozen rule
functions (bug, kind, fired_missing and their patterns) are lifted verbatim,
by AST, from exp_b_trace.py and exp_b_missing_name.py; nothing else of those
files is executed.

Data files are untrusted: they are read as JSON or text and never executed.

Usage: python -X utf8 -I recount_c.py DATA_DIR WANT_TXT OUT_JSON [--allow-missing]

Stops before opening any report if a file listed in WANT_TXT is absent from
DATA_DIR (download not complete), unless --allow-missing is given.
"""
import ast
import hashlib
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict
from fractions import Fraction

RULES = os.path.dirname(os.path.abspath(__file__))
SEED, B = 20270101, 10000
EXTRA_SEEDS = (1, 2, 3, 4, 5)          # only to show the Monte Carlo spread
FAIL = ("form", "nan", "content", "bug")
SHORT = {"bug_match": "bug", "content": "content", "nan_value": "nan", "form": "form"}


# ---------------------------------------------------------------- frozen rules
def lift_rules():
    ns, prov = {"re": re}, {}
    for fn, names in (("exp_b_trace.py", ("bug", "FORM_RE", "kind")),
                      ("exp_b_missing_name.py",
                       ("PATH_STMT", "PATH_ERR", "NAME_STMT", "NAME_ERR", "fired_missing"))):
        with open(os.path.join(RULES, fn), encoding="utf-8") as fh:
            src = fh.read()
        got = {}
        for node in ast.parse(src).body:
            nm = node.name if isinstance(node, ast.FunctionDef) else (
                node.targets[0].id if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) else None)
            if nm in names:
                got[nm] = ast.get_source_segment(src, node)
        if set(got) != set(names):
            raise SystemExit(f"rules missing in {fn}: {set(names) - set(got)}")
        text = "\n\n".join(got[n] for n in names)
        exec(compile(text, fn, "exec"), ns)
        prov[fn] = {"names": names, "sha256_of_extracted_source": hashlib.sha256(text.encode()).hexdigest()}
    return ns, prov


# --------------------------------------------------------------------- loading
def longp(p):
    p = os.path.abspath(p)
    return "\\\\?\\" + p if os.name == "nt" and not p.startswith("\\\\") else p


def read_bytes(p):
    with open(longp(p), "rb") as fh:
        return fh.read()


DIR_RE = re.compile(r"^(?P<agent>.+)-(?P<arm>no|with)-skills__(?P<model>.+)-src-paper-v1$")


def parse_listing(want):
    """want.txt -> {(submission, run, trial): {relative file: path}}"""
    trials = defaultdict(dict)
    with open(want, encoding="utf-8") as fh:
        lines = [x.strip() for x in fh if x.strip()]
    for ln in lines:
        p = ln.split("/")
        if p[:3] != ["submissions", "skillsbench", "v1.1"] or ".." in p or len(p) < 7:
            raise SystemExit(f"unexpected path in listing: {ln!r}")
        trials[(p[3], p[4], p[5])]["/".join(p[6:])] = ln
    return trials, lines


def fired(test):
    """The statement and error that the frozen rules are defined on: the last
    '>' line, and the first four 'E ' lines, of the trace (or the message)."""
    txt = test.get("trace") or test.get("message") or ""
    if not isinstance(txt, str):
        txt = ""
    stmt, err = "", []
    for ln in txt.splitlines():
        if ln[:1] == ">":
            stmt = ln[1:].strip()
        elif ln[:2] == "E " and len(err) < 4:
            err.append(ln[1:].strip())
    return stmt, err


def read_report(path):
    """(list of tests, None) or (None, reason)"""
    try:
        d = json.loads(read_bytes(path))
    except FileNotFoundError:
        return None, "ctrf_listed_but_absent_on_disk"
    except (ValueError, RecursionError):
        return None, "ctrf_does_not_parse"
    res = d.get("results") if isinstance(d, dict) else None
    tests = res.get("tests") if isinstance(res, dict) else None
    if not isinstance(tests, list) or not all(isinstance(t, dict) for t in tests):
        return None, "ctrf_has_no_test_list"
    if not tests:
        return None, "ctrf_lists_zero_tests"
    return tests, None


def read_reward(path):
    try:
        return float(read_bytes(path).decode("utf-8", "replace").strip())
    except (FileNotFoundError, ValueError):
        return None


def trial_class(kinds):
    """Order from the plan: bug (any), content (any), nan, form (every)."""
    if not kinds:
        return "pass"
    for k in ("bug", "content", "nan"):
        if k in kinds:
            return k
    return "form"


def load(data, listing, ns):
    out, diag = [], {"test_status": Counter(), "failing_tests": 0, "failing_tests_without_statement": 0,
                     "failing_tests_without_error_line": 0, "failing_test_kinds": Counter()}
    for (sub, run, trial), files in sorted(listing.items()):
        m = DIR_RE.match(sub)
        if not m:
            raise SystemExit(f"cannot read model and arm from {sub!r}")
        task = trial.split("__", 1)[0]
        r = {"sub": sub, "run": run, "trial": trial, "task": task, "model": m["model"],
             "arm": "without" if m["arm"] == "no" else "with", "cls": None, "why": None,
             "reward": None, "cls_failed_only": None, "miss2": False, "miss4": False, "sha": None}
        if "verifier/reward.txt" in files:
            r["reward"] = read_reward(os.path.join(data, files["verifier/reward.txt"]))
        if "verifier/ctrf.json" not in files:
            r["why"] = "no_ctrf_in_listing"
        else:
            path = os.path.join(data, files["verifier/ctrf.json"])
            tests, r["why"] = read_report(path)
            if tests is not None:
                r["sha"] = hashlib.sha256(read_bytes(path)).hexdigest()
                kinds, strict, m2, m4 = [], [], [], []
                for t in tests:
                    st = t.get("status")
                    diag["test_status"][str(st)[:20]] += 1
                    if st in ("passed", "skipped"):
                        continue
                    stmt, err = fired(t)
                    k = SHORT[ns["kind"](task, stmt, err)]
                    assert (k == "bug") == bool(ns["bug"](task, stmt, err))
                    kinds.append(k)
                    if st == "failed":
                        strict.append(k)
                    m2.append(any(ns["fired_missing"]({"statement": stmt, "error": err[:2]})))
                    m4.append(any(ns["fired_missing"]({"statement": stmt, "error": err})))
                    diag["failing_tests"] += 1
                    diag["failing_tests_without_statement"] += not stmt
                    diag["failing_tests_without_error_line"] += not err
                    diag["failing_test_kinds"][k] += 1
                r["cls"], r["cls_failed_only"] = trial_class(kinds), trial_class(strict)
                r["miss2"], r["miss4"] = bool(m2) and all(m2), bool(m4) and all(m4)
                r["all_skipped"] = all(t.get("status") == "skipped" for t in tests)
        out.append(r)
    return out, diag


# ------------------------------------------------------------------ estimation
def make_cells(trials, label):
    """label(trial) -> a set of labels, or None to leave the trial out.
    Returns {(model, task): {"without": [sets], "with": [sets]}} with both arms present."""
    c = defaultdict(lambda: {"without": [], "with": []})
    for t in trials:
        lab = label(t)
        if lab is not None:
            c[(t["model"], t["task"])][t["arm"]].append(lab)
    return {k: v for k, v in sorted(c.items()) if v["without"] and v["with"]}


def resamples(n, seed, b=B):
    rng = random.Random(seed)
    for _ in range(b):
        yield [rng.randrange(n) for _ in range(n)]


def pct(vals):
    """Percentile interval, order statistics 251 and 9750 of 10000 (scaled if some are undefined)."""
    if not vals:
        return None
    s = sorted(vals)
    return [s[int(0.025 * len(s))], s[max(int(0.975 * len(s)) - 1, 0)]]


def decompose(cells, classes, groups, seed=SEED):
    """Mean drops, lift, and for each named group of classes (drop / lift).
    Cell values are exact: integers over a common denominator."""
    if not cells:
        return None
    L = math.lcm(*[len(v[a]) for v in cells.values() for a in v])

    def share(rows, k):
        return sum(k in s for s in rows) * (L // len(rows))

    keys = ["pass", *classes]
    by_task = defaultdict(lambda: [0] * (len(keys) + 1))
    for (_, task), v in cells.items():
        row = by_task[task]
        for i, k in enumerate(keys):
            row[i] += share(v["without"], k) - share(v["with"], k)
        row[-1] += 1
    tasks = sorted(by_task)
    tot = [sum(by_task[t][i] for t in tasks) for i in range(len(keys) + 1)]
    n = tot[-1]
    assert n == len(cells)
    pos = {k: i for i, k in enumerate(keys)}
    lift = -tot[0]
    bd = {k: [] for k in keys}
    bl, bs, undef, neg = [], {g: [] for g in groups}, 0, 0
    rows = [by_task[t] for t in tasks]
    for idx in resamples(len(tasks), seed):
        s = [sum(col) for col in zip(*(rows[i] for i in idx))]
        m = s[-1] * L
        for k in keys:
            bd[k].append(s[pos[k]] / m)
        bl.append(-s[0] / m)
        if s[0] == 0:
            undef += 1
            continue
        neg += s[0] > 0
        for g, ks in groups.items():
            bs[g].append(sum(s[pos[k]] for k in ks) / -s[0])

    def pts(x):
        return None if x is None else [100 * v for v in x]
    return {
        "cells": n, "tasks": len(tasks),
        "trials_in_cells": {a: sum(len(v[a]) for v in cells.values()) for a in ("without", "with")},
        "pass_share_mean_over_cells": {a: float(sum(Fraction(sum("pass" in s for s in v[a]), len(v[a]))
                                                    for v in cells.values()) / n) for a in ("without", "with")},
        "lift_points": 100 * lift / (L * n), "lift_ci95_points": pts(pct(bl)),
        "drop_points": {k: 100 * tot[pos[k]] / (L * n) for k in keys},
        "drop_ci95_points": {k: pts(pct(bd[k])) for k in keys},
        "share_of_lift": {g: (sum(tot[pos[k]] for k in ks) / lift if lift else None) for g, ks in groups.items()},
        "share_of_lift_ci95": {g: pct(bs[g]) for g in groups},
        "bootstrap": {"resamples": B, "seed": seed, "resamples_with_zero_lift_left_out_of_S": undef,
                      "resamples_with_negative_lift_kept": neg},
        "_sum_check": sum(tot[pos[k]] for k in classes) == lift,
    }


def verdict(s_ci, lift_ci):
    if s_ci is None or lift_ci is None or lift_ci[0] <= 0 <= lift_ci[1]:
        return "no verdict"
    if s_ci[1] < 0.10:
        return "fewer form failures explain little of the lift"
    if s_ci[0] > 0.25:
        return "a substantial share"
    return "between"


def pooled_share(rows, hit):
    """Pooled share over trials with a task-clustered interval."""
    by = defaultdict(lambda: [0, 0])
    for r in rows:
        by[r["task"]][0] += hit(r)
        by[r["task"]][1] += 1
    cl = [by[t] for t in sorted(by)]
    if not cl:
        return {"k": 0, "n": 0, "share": None, "ci95": None, "tasks": 0}
    k, n = sum(a for a, _ in cl), sum(b for _, b in cl)
    st = [sum(cl[i][0] for i in ix) / sum(cl[i][1] for i in ix) for ix in resamples(len(cl), SEED)]
    return {"k": k, "n": n, "share": k / n, "ci95": pct(st), "tasks": len(cl)}


def lift_weighted(cells):
    """Secondary 4: sum(lift_c * q_c) / sum(lift_c) over cells with lift_c > 0, where q_c is the
    share of form or nan among the no-skill failures of the cell."""
    by, used = defaultdict(lambda: [Fraction(0), Fraction(0)]), 0
    for (_, task), v in cells.items():
        p = {a: Fraction(sum("pass" in s for s in v[a]), len(v[a])) for a in v}
        lift = p["with"] - p["without"]
        if lift <= 0:
            continue
        bad = [s for s in v["without"] if "pass" not in s]
        by[task][0] += lift * Fraction(sum(bool(s & {"form", "nan"}) for s in bad), len(bad))
        by[task][1] += lift
        used += 1
    if not used:
        return {"cells": 0, "tasks": 0, "share": None, "ci95": None}
    cl = [(float(by[t][0]), float(by[t][1])) for t in sorted(by)]
    st = [sum(cl[i][0] for i in ix) / sum(cl[i][1] for i in ix) for ix in resamples(len(cl), SEED)]
    return {"cells": used, "tasks": len(cl), "ci95": pct(st),
            "share": float(sum(x[0] for x in by.values()) / sum(x[1] for x in by.values()))}


# ------------------------------------------------------------------------ main
def analyse(trials):
    groups = {"S": ("form", "nan")}
    res = {}
    primary_cells = make_cells(trials, lambda t: {t["cls"]} if t["cls"] else None)
    p = decompose(primary_cells, FAIL, groups)
    if p is None:
        raise SystemExit("no cell has a usable trial in both arms")
    assert p["_sum_check"]
    p["verdict"] = verdict(p["share_of_lift_ci95"]["S"], p["lift_ci95_points"])
    p["S_ci95_with_other_seeds"] = {
        str(s): decompose(primary_cells, FAIL, groups, seed=s)["share_of_lift_ci95"]["S"] for s in EXTRA_SEEDS}
    res["primary"] = p

    # Secondary 1. "missing" is laid over the primary classes, so it is not part of the sum to the lift.
    def missing(field, skip_bug=False):
        def lab(t):
            if not t["cls"]:
                return None
            hit = t[field] and not (skip_bug and t["cls"] == "bug")
            return {t["cls"], "missing"} if hit else {t["cls"]}
        d = decompose(make_cells(trials, lab), (*FAIL, "missing"), {"missing": ("missing",)})
        return {"drop_points": d["drop_points"]["missing"], "drop_ci95_points": d["drop_ci95_points"]["missing"],
                "share_of_lift": d["share_of_lift"]["missing"], "share_of_lift_ci95": d["share_of_lift_ci95"]["missing"],
                "trials": {a: dict(Counter(t["cls"] for t in trials if t["cls"] and t[field] and t["arm"] == a
                                           and not (skip_bug and t["cls"] == "bug"))) for a in ("without", "with")}}
    res["secondary_1_missing_path_or_name"] = {
        "two_error_lines": missing("miss2"), "four_error_lines": missing("miss4"),
        "two_error_lines_without_bug_trials": missing("miss2", True)}

    res["secondary_2_by_model"] = {
        m: decompose({k: v for k, v in primary_cells.items() if k[0] == m}, FAIL, groups)
        for m in sorted({k[0] for k in primary_cells})}

    usable_failed = [t for t in trials if t["cls"] in FAIL]

    def fn(t):
        return t["cls"] in ("form", "nan")
    res["secondary_3_form_or_nan_among_failed"] = {
        "all_usable_trials": {a: pooled_share([t for t in usable_failed if t["arm"] == a], fn) for a in ("without", "with")},
        "trials_in_primary_cells_only": {
            a: pooled_share([t for t in usable_failed if t["arm"] == a and (t["model"], t["task"]) in primary_cells], fn)
            for a in ("without", "with")}}

    res["secondary_4_lift_weighted"] = lift_weighted(primary_cells)

    def with_no_report(t):
        if t["cls"]:
            return {t["cls"]}
        return {"no_report"} if t["reward"] == 0 else None
    s = decompose(make_cells(trials, with_no_report), (*FAIL, "no_report"), groups)
    assert s["_sum_check"]
    s["verdict_rule_applied"] = verdict(s["share_of_lift_ci95"]["S"], s["lift_ci95_points"])
    s["no_report_trials"] = {a: sum(with_no_report(t) == {"no_report"} and t["arm"] == a for t in trials)
                             for a in ("without", "with")}
    res["sensitivity_no_report"] = s

    alt = decompose(make_cells(trials, lambda t: {t["cls_failed_only"]} if t["cls"] else None), FAIL, groups)
    alt["verdict_rule_applied"] = verdict(alt["share_of_lift_ci95"]["S"], alt["lift_ci95_points"])
    alt["trials_whose_class_changes"] = sum(t["cls"] != t["cls_failed_only"] for t in trials)
    res["check_only_status_failed_counts_as_failing"] = alt
    return res, primary_cells


def main(data, want, out, *flags):
    ns, prov = lift_rules()
    listing, lines = parse_listing(want)
    absent = [x for x in lines if not os.path.isfile(longp(os.path.join(data, x)))]
    if absent and "--allow-missing" not in flags:
        print(f"STOP: {len(absent)} of {len(lines)} listed files are not on disk, e.g. {absent[:3]}\n"
              "No report was opened. Finish the download, or pass --allow-missing.", file=sys.stderr)
        return 3
    trials, diag = load(data, listing, ns)
    usable = [t for t in trials if t["cls"]]
    res, cells = analyse(trials)

    per = {}
    for m in sorted({t["model"] for t in trials}):
        for a in ("without", "with"):
            sel = [t for t in trials if t["model"] == m and t["arm"] == a]
            per[f"{m}|{a}"] = {"listed": len(sel), "usable": sum(bool(t["cls"]) for t in sel),
                               "unusable": dict(Counter(t["why"] for t in sel if not t["cls"])),
                               "classes": dict(Counter(t["cls"] for t in sel if t["cls"])),
                               "cells": sum(1 for k in cells if k[0] == m)}
    shas = Counter((t["sub"], t["task"], t["sha"]) for t in usable)
    result = {
        "trials": {
            "listed": len(trials), "ctrf_listed": sum(x.endswith("/verifier/ctrf.json") for x in lines),
            "usable": len(usable), "unusable": len(trials) - len(usable),
            "unusable_why": dict(Counter(t["why"] for t in trials if not t["cls"])),
            "unusable_why_by_reward": dict(Counter(f'{t["why"]}|reward={t["reward"]}' for t in trials if not t["cls"])),
            "usable_by_arm": dict(Counter(t["arm"] for t in usable)),
            "classes_by_arm": {a: dict(Counter(t["cls"] for t in usable if t["arm"] == a)) for a in ("without", "with")},
            "usable_trials_outside_cells": sum((t["model"], t["task"]) not in cells for t in usable),
            "per_model_and_arm": per},
        **res,
        "diagnostics": {
            "models": len({t["model"] for t in trials}), "submission_directories": len({t["sub"] for t in trials}),
            "files_absent_on_disk": len(absent), "test_status": dict(diag["test_status"]),
            "failing_tests": diag["failing_tests"], "failing_test_kinds": dict(diag["failing_test_kinds"]),
            "failing_tests_without_statement": diag["failing_tests_without_statement"],
            "failing_tests_without_error_line": diag["failing_tests_without_error_line"],
            "pass_by_report_but_reward_below_1": sum(t["cls"] == "pass" and t["reward"] is not None and t["reward"] < 1 for t in usable),
            "fail_by_report_but_reward_1_or_more": sum(t["cls"] != "pass" and t["reward"] is not None and t["reward"] >= 1 for t in usable),
            "usable_without_reward": sum(t["reward"] is None for t in usable),
            "pass_trials_where_every_test_was_skipped": sum(t["cls"] == "pass" and t["all_skipped"] for t in usable),
            "byte_identical_reports_within_model_arm_task": sum(n - 1 for n in shas.values() if n > 1),
            "frozen_rules": prov},
        "cells_detail": [{"model": m, "task": k, **{a: dict(Counter(next(iter(s)) for s in v[a])) for a in v}}
                         for (m, k), v in cells.items()],
        "trial_classes": [{"path": f'{t["sub"]}/{t["run"]}/{t["trial"]}', "class": t["cls"] or "unusable",
                           "why": t["why"], "missing_2": t["miss2"], "missing_4": t["miss4"]} for t in trials],
    }
    with open(longp(out), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, indent=1)
    print(json.dumps({k: v for k, v in result.items() if k not in ("cells_detail", "trial_classes")}, indent=1))
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    sys.exit(main(*sys.argv[1:]))
