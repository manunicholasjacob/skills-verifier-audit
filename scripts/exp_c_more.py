#!/usr/bin/env python3
"""Analyses added by PREREG_C.md, Amendment 2.

Usage: python3 -I exp_c_more.py EXP_C_TRIALS_JSON LABEL_DIR NOREPORT_TSV SNAPSHOT_TASKS OUT_JSON
LABEL_DIR holds the files of Amendment 1 and types/{A_1,A_2,B_1,B_2,third}.json. NOREPORT_TSV has one line per run
without a per-test report: model, arm, task, run folder, reward.
"""
import csv
import glob
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_c_items import key  # noqa: E402
from exp_c_label import kappa, load  # noqa: E402

B, SEED = 10000, 20270103
ARMS = ("without", "with")
TYPES = ("no_file", "missing_part", "name", "type_format", "content", "unclear")


def ci(v, d=5):
    v = sorted(v)
    return [round(v[int(0.025 * len(v))], d), round(v[int(0.975 * len(v)) - 1], d)]


def boot(rows, stat):
    """rows: list of (task, vector); stat maps the mean vector to a list of numbers."""
    by = defaultdict(list)
    for t, v in rows:
        by[t].append(v)
    sums = [([sum(x) for x in zip(*v)], len(v)) for v in by.values()]

    def one(pick):
        n = sum(k for _, k in pick)
        return stat([sum(x) / n for x in zip(*(s for s, _ in pick))])
    rng, k = random.Random(SEED), len(sums)
    draws = [one([sums[rng.randrange(k)] for _ in range(k)]) for _ in range(B)]
    return [[round(p, 5), ci([d[i] for d in draws])] for i, p in enumerate(one(sums))]


def cellrows(tr, f, classes):
    c = defaultdict(lambda: {"with": [], "without": []})
    for t in tr:
        c[t["model"], t["task"]][t["arm"]].append(f(t))
    out = []
    for (m, task), v in sorted(c.items()):
        if v["with"] and v["without"]:
            out.append((task, [v[a].count(k) / len(v[a]) for a in ARMS for k in classes]))
    return out


def share(tr, f, num=("form",)):
    """gain, drop in the classes num, drop / gain"""
    rows = cellrows(tr, lambda t: "pass" if f(t) == "pass" else "num" if f(t) in num else "rest", ("pass", "num"))
    r = boot(rows, lambda m: [m[2] - m[0], m[1] - m[3], (m[1] - m[3]) / (m[2] - m[0]) if m[2] != m[0] else 0.0])
    return {"cells": len(rows), "tasks": len({t for t, _ in rows}), "gain": r[0], "drop": r[1], "S": r[2]}


def conditional(tr, f):
    def stat(m):
        p0, f0, p1, f1 = m
        a0, a1 = p0 + f0, p1 + f1
        q0, q1, g = p0 / a0, p1 / a1, p1 - p0
        return [1 - q0, 1 - q1, q1 - q0, (q1 - q0) * (a0 + a1) / 2 / g, (q1 - q0) * a0 / g, (q1 - q0) * a1 / g, a0, a1]
    r = boot(cellrows(tr, f, ("pass", "form")), stat)
    return dict(zip(("rate_without", "rate_with", "fall", "share_of_gain", "share_form_first", "share_form_last",
                     "content_ok_without", "content_ok_with"), r))


def within_pairs(tr, f):
    """fall in form / (form + pass), averaged over the pairs that have such runs in both conditions"""
    rows = [(t, m[1] / (m[0] + m[1]) - m[3] / (m[2] + m[3])) for t, m in cellrows(tr, f, ("pass", "form")) if m[0] + m[1] and m[2] + m[3]]
    return {"pairs": len(rows), "fall": boot([(t, [x]) for t, x in rows], lambda m: m)[0]}


def scales(tr, f):
    """ratio of the two pass rates, strict and with form forgiven"""
    r = boot(cellrows(tr, f, ("pass", "form")), lambda m: [m[2] / m[0], (m[2] + m[3]) / (m[0] + m[1])])
    return {"strict": r[0], "forgiven": r[1]}


def main(trials, d, norep, snap, out):
    tr = json.load(open(trials, encoding="utf-8"))["all_trials"]
    ids = json.load(open(os.path.join(d, "map.json"), encoding="utf-8"))
    A, Bl = load(d, "A"), load(d, "B")
    T = {x["id"]: x["label"] for x in json.load(open(os.path.join(d, "third.json"), encoding="utf-8"))}
    F = {i: A[i] if A[i] == Bl[i] else T[i] for i in A}
    U = [t for t in tr if t["cls"] != "no_report"]
    for t in U:
        t["ids"] = [ids[key(t["task"], f)] for f in t["fired"]]

    def by(lab, wide=False):
        def f(t):
            if t["cls"] in ("pass", "bug_match"):
                return t["cls"]
            ls = [lab[i] == "form" for i in t["ids"]]
            return "form" if (any(ls) if wide else all(ls)) else "content"
        return f
    cl = by(F)
    R = {"labelled": share(U, cl), "conditional": conditional(U, cl),
         "conditional_reader_A": conditional(U, by(A)), "conditional_reader_B": conditional(U, by(Bl)),
         "reader_A": share(U, by(A)), "reader_B": share(U, by(Bl)),
         "wide": share(U, by(F, True))}
    R["within_pairs"], R["pass_rate_ratio"] = within_pairs(U, cl), scales(U, cl)
    R["pass_rate_ratio_rules"] = scales(U, lambda t: "form" if t["cls"] == "nan_value" else t["cls"])
    R["pooled_counts"] = {a: Counter(cl(t) for t in U if t["arm"] == a) for a in ARMS}
    R["both_form_and_content"] = {a: sum(by(F, True)(t) == "form" and cl(t) == "content" for t in U if t["arm"] == a) for a in ARMS}
    old = [t for t in U if t["trial"].startswith("2026-01-29")]
    R["june_reports"] = [len(U) - len(old), sorted({t["model"] for t in U if t not in old}),
                         len({t["task"] for t in U}) - len({t["task"] for t in old})]
    R["without_june"], R["conditional_without_june"] = share(old, cl), conditional(old, cl)
    R["without_june_registered"] = share(old, lambda t: t["cls"], ("form", "nan_value"))
    # could the form-only failure hide a content failure?
    inv = {v: k.split("\x1f")[:2] for k, v in ids.items()}
    con = {tuple(inv[i]) for i, x in F.items() if x != "form"}

    def hid(t):
        c = cl(t)
        return "form_h" if c == "form" and any((t["task"], f["test"]) in con for f in t["fired"]) else c
    R["could_hide"] = {"counts": {a: sum(hid(t) == "form_h" for t in U if t["arm"] == a) for a in ARMS},
                       "hide": share(U, hid, ("form_h",)), "not_hide": share(U, hid)}
    # weights and subsets
    n = Counter((t["model"], t["task"], t["arm"]) for t in U)
    full = [t for t in U if all(n[t["model"], t["task"], a] >= 3 for a in ARMS)]
    R["three_runs"], R["conditional_three_runs"] = share(full, cl), conditional(full, cl)
    pool = [(t["task"], [t["arm"] == a and v for a in ARMS for v in (1, cl(t) == "pass", cl(t) == "form")]) for t in U]
    R["runs_equal"] = dict(zip(("gain", "drop", "S"), boot(pool, lambda m: [
        m[4] / m[3] - m[1] / m[0], m[2] / m[0] - m[5] / m[3], (m[2] / m[0] - m[5] / m[3]) / (m[4] / m[3] - m[1] / m[0])])))
    src, ver = {}, {}
    for t in {t["task"] for t in U}:
        ps = [p for p in glob.glob(os.path.join(snap, t, "**", "*.py"), recursive=True) if "skills" not in os.path.relpath(p, snap).split(os.sep)]
        src[t] = re.sub(r"\s+", "", "\n".join(open(p, encoding="utf-8", errors="replace").read() for p in ps))
        ver[t] = re.sub(r"\s+", "", "\n".join(open(p, encoding="utf-8", errors="replace").read() for p in ps
                                              if os.path.relpath(p, os.path.join(snap, t)).split(os.sep)[0] == "verifier"))
    st = [(t["task"], re.sub(r"\s+", "", f["statement"].rstrip("\\"))) for t in U for f in t["fired"]]
    st = [(t, s) for t, s in st if len(s) >= 8]
    bad = {t for t, s in st if s not in ver[t]}
    R["statements_in_v11"] = [sum(s in ver[t] for t, s in st), len(st)]
    R["statements_in_v11_any_file"] = sum(s in src[t] for t, s in st)
    R["same_statements"] = share([t for t in U if t["task"] not in bad], cl)
    # disputed items resolved by condition
    for a in ARMS:
        def f(t, a=a):
            if t["cls"] in ("pass", "bug_match"):
                return t["cls"]
            ok = all((t["arm"] == a) if A[i] != Bl[i] and "form" in (A[i], Bl[i]) else F[i] == "form" for i in t["ids"])
            return "form" if ok else "content"
        R[f"disputed_form_{a}"] = share(U, f)
    R["disputed_form_items"] = sum(A[i] != Bl[i] and "form" in (A[i], Bl[i]) for i in A)
    # tasks used in Experiment A against the others
    ea = {r["task"] for r in json.load(open(os.path.join(os.path.dirname(os.path.abspath(out)), "exp_a.json"), encoding="utf-8"))["rows"]}
    R["gain_exp_a_tasks"] = share([t for t in U if t["task"] in ea], cl)
    R["gain_other_tasks"] = share([t for t in U if t["task"] not in ea], cl)
    # runs without a report
    nr = list(csv.DictReader(open(norep, encoding="utf-8", newline=""), delimiter="\t"))
    rw = lambda x: float(x["reward"]) if x["reward"] not in ("", "NA") else None  # noqa: E731
    ex = [{"model": x["model"], "arm": x["arm"], "task": x["task"], "extra": "pass" if rw(x) == 1 else "unclassified"} for x in nr]
    g = lambda t: t.get("extra") or cl(t)  # noqa: E731
    R["no_report"] = {a: {"runs": sum(x["arm"] == a for x in nr), "pass": sum(x["arm"] == a and rw(x) == 1 for x in nr),
                          "zero": sum(x["arm"] == a and rw(x) == 0 for x in nr)} for a in ARMS}
    R["all_runs"] = {"runs": len(U) + len(ex), "form": share(U + ex, g), "unclassified": share(U + ex, g, ("unclassified",))}
    R["partial_reward_passes"] = sum(t["cls"] == "pass" and t["reward"] is not None and t["reward"] < 1 for t in U)
    R["reward_rule_gain"] = share(U, lambda t: "pass" if (t["reward"] == 1) else "x", ("x",))["gain"]
    # types
    td = os.path.join(d, "types")
    if os.path.exists(os.path.join(td, "third.json")):
        rd = lambda p: {x["id"]: x["label"] for x in json.load(open(os.path.join(td, p), encoding="utf-8"))}  # noqa: E731
        a, b, c = {**rd("A_1.json"), **rd("A_2.json")}, {**rd("B_1.json"), **rd("B_2.json")}, rd("third.json")
        want = {i for i in A if A[i] != "content" or Bl[i] != "content"}
        assert set(a) == set(b) == want and set(c) == {i for i in a if a[i] != b[i]}, (len(a), len(b), len(want), len(c))
        assert set(a.values()) | set(b.values()) | set(c.values()) <= set(TYPES)
        Y = {i: a[i] if a[i] == b[i] else c[i] for i in a}
        R["types"] = {"items": len(Y), "agreement_and_kappa": kappa(a, b), "ties": len(c), "final": Counter(Y.values()),
                      "of_form_items": Counter(Y[i] for i in Y if F[i] == "form")}

        def guide(drop):
            return {i: ("form" if F[i] == "form" and Y.get(i) not in drop else "content") for i in F}
        for nm, drop in (("guide", ("content", "unclear")), ("guide_no_file", ("content", "unclear", "no_file")),
                         ("guide_no_file_part", ("content", "unclear", "no_file", "missing_part"))):
            f = by(guide(drop))
            R[nm], R["conditional_" + nm] = share(U, f), conditional(U, f)
            R[nm]["counts"] = {x: sum(f(t) == "form" for t in U if t["arm"] == x) for x in ARMS}
            R["within_pairs_" + nm], R["pass_rate_ratio_" + nm] = within_pairs(U, f), scales(U, f)
        # the guide in both directions: items that the first labels settled as content and the guide puts under form
        H = {i: "form" if Y.get(i) in TYPES[:4] else "content" for i in F}
        R["types"]["added_by_guide"] = Counter(Y[i] for i in Y if F[i] != "form" and H[i] == "form")
        R["guide_both"], R["conditional_guide_both"] = share(U, by(H)), conditional(U, by(H))
        tab = {x: Counter() for x in ARMS}
        top = defaultdict(Counter)
        for t in U:
            if cl(t) == "form":
                ks = {Y[i] for i in t["ids"]}
                k = ks.pop() if len(ks) == 1 else "several"
                tab[t["arm"]][k] += 1
                top[k][t["task"]] += 1
        R["types"]["runs"] = tab
        R["types"]["top_by_arm"] = {k: {a: Counter(t["task"] for t in U if t["arm"] == a and cl(t) == "form" and {Y[i] for i in t["ids"]} == {k}).most_common(4)
                                        for a in ARMS} for k in TYPES}
        R["types"]["top_tasks"] = {k: v.most_common(3) for k, v in top.items()}
    # pairs where every run failed without skills and every run passed with them
    C = defaultdict(lambda: {"with": [], "without": []})
    for t in U:
        C[t["model"], t["task"]][t["arm"]].append(t)
    C = {k: v for k, v in C.items() if v["with"] and v["without"]}
    sh = lambda v, c: sum(cl(t) == c for t in v) / len(v)  # noqa: E731
    flip = {k for k, v in C.items() if sh(v["without"], "pass") == 0 and sh(v["with"], "pass") == 1}
    ff = {k for k in flip if sh(C[k]["without"], "form") == 1}
    R["flips"] = {"pairs": len(flip), "form_only": len(ff), "form_only_tasks": sorted({k[1] for k in ff})}
    # planned secondary: share of form among failures without skills, weighted by the gain, pairs with a gain
    num = {"rules": 0.0, "labels": 0.0}
    den = 0.0
    for v in C.values():
        g, bad = sh(v["with"], "pass") - sh(v["without"], "pass"), [t for t in v["without"] if t["cls"] != "pass"]
        if g > 0:
            den += g
            num["rules"] += g * sum(t["cls"] in ("form", "nan_value") for t in bad) / len(bad)
            num["labels"] += g * sum(cl(t) == "form" for t in bad) / len(bad)
    R["gain_weighted_form_share"] = {k: round(x / den, 4) for k, x in num.items()}
    R["offer_letter_points"] = [round(sum(sh(v[x], c) * s for k, v in C.items() if k[1] == "offer-letter-generator"
                                          for x, s in y) / len(C), 5) for c, y in
                                (("pass", (("with", 1), ("without", -1))), ("form", (("without", 1), ("with", -1))))]
    # fewest label changes (greedy) that raise S to 10% and 25%
    G, gain = dict(F), sum(sh(v["with"], "pass") - sh(v["without"], "pass") for v in C.values())
    w = {}
    for v in C.values():
        for a, s in (("without", 1), ("with", -1)):
            for t in v[a]:
                w[id(t)] = s / len(v[a])
    fl = [t for t in U if id(t) in w and t["cls"] not in ("pass", "bug_match")]
    use = defaultdict(list)
    for t in fl:
        for i in set(t["ids"]):
            use[i].append(t)
    ok = lambda t, L: all(L[i] == "form" for i in t["ids"])  # noqa: E731
    cur, goal, R["label_changes"] = sum(w[id(t)] for t in fl if ok(t, G)), [0.10, 0.25], {}
    for step in range(1, 60):
        best = (0.0, None)
        for i, ts in use.items():
            H = {**{j: G[j] for t in ts for j in t["ids"]}, i: "content" if G[i] == "form" else "form"}
            d = sum(w[id(t)] * (ok(t, H) - ok(t, G)) for t in ts)
            best = max(best, (d, i), key=lambda x: x[0])
        G[best[1]] = "content" if G[best[1]] == "form" else "form"
        cur += best[0]
        while goal and cur / gain >= goal[0]:
            R["label_changes"][str(goal.pop(0))] = step
        if not goal:
            break
    json.dump(R, open(out, "w", encoding="utf-8", newline="\n"), indent=1)
    print(json.dumps(R, indent=None)[:9000])
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:6]))
