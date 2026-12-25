#!/usr/bin/env python3
"""Second, independent computation of the manuscript's numbers.

Written separately from the audit scripts and sharing no code with them:
  - reward type is re-derived with plain string handling of test.sh and
    test_outputs.py (no regular expressions from coverage_analysis.py);
  - the mutation counts are re-tallied from the per-trial records that
    robustness.py produced in its own re-execution of the mutation study,
    and compared with mutation_study.py's separate run;
  - recoverability counts are re-tallied from the per-task rows;
  - Wilson intervals are recomputed by solving the score-test quadratic
    directly rather than with the closed form used in robustness.py;
  - every macro in numbers.tex is checked against these values.

Usage: python3 verify_numbers.py SNAPSHOT_DIR RESULTS_DIR LABEL
Exit status is non-zero if any check fails.
"""
import json
import math
import os
import sys


def wilson_quadratic(k, n, z=1.959963984540054):
    # solve (p_hat - p)^2 = z^2 p (1 - p) / n for p
    ph = k / n
    a = 1 + z * z / n
    b = -(2 * ph + z * z / n)
    c = ph * ph
    disc = math.sqrt(b * b - 4 * a * c)
    return ((-b - disc) / (2 * a), (-b + disc) / (2 * a))


def binary_by_hand(task_dir):
    sh_path = os.path.join(task_dir, "verifier", "test.sh")
    py_path = os.path.join(task_dir, "verifier", "test_outputs.py")
    vdir = os.path.dirname(py_path)
    for f in os.listdir(vdir):
        if f.endswith(".py") and "reward.txt" in open(os.path.join(vdir, f), encoding="utf-8").read():
            return False
    sh = open(sh_path, encoding="utf-8").read() if os.path.exists(sh_path) else ""
    written = []
    for line in sh.splitlines():
        line = line.split("#", 1)[0]
        for part in line.replace(";", "\n").splitlines():
            part = part.strip()
            for kw in ("then ", "else ", "do "):
                if part.startswith(kw):
                    part = part[len(kw):].strip()
            if part.startswith("echo") and "reward.txt" in part and ">" in part:
                value = part[len("echo"):part.index(">")].strip().strip("'\"")
                written.append(value)
    return bool(written) and set(written) <= {"0", "1"}


def main(snap, res, label):
    fails = 0

    def check(name, got, want):
        nonlocal fails
        ok = str(got) == str(want)
        fails += not ok
        print(f"{'OK  ' if ok else 'FAIL'} {name:<44} independent={got!s:<12} reported={want}")

    macros = {}
    for line in open(os.path.join(res, "numbers.tex"), encoding="utf-8"):
        if line.startswith("\\newcommand"):
            name = line.split("{\\", 1)[1].split("}", 1)[0]
            val = line.rsplit("{", 1)[1].rsplit("}", 1)[0]
            macros[name] = val

    tasks = os.path.join(snap, "tasks")
    names = sorted(os.listdir(tasks))
    with_py = [t for t in names if os.path.exists(os.path.join(tasks, t, "verifier", "test_outputs.py"))]
    check("tasks in snapshot", len(names), 87)
    check("pytest verifiers", len(with_py), macros["nVerifiers"])
    nbin = sum(binary_by_hand(os.path.join(tasks, t)) for t in with_py)
    check("all-or-nothing verifiers", nbin, macros["aonK"])

    rec = json.load(open(os.path.join(res, f"recoverability_{label}.json")))
    rows = rec["per_task"]
    graded = [r for r in rows if r["asserted"] > 0]
    check("tasks with asserted outputs", len(graded), macros["recFullN"])
    check("fully recovered", sum(r["recovered"] == r["asserted"] for r in graded), macros["recFullK"])
    check("no literal output path", sum(r["asserted"] == 0 for r in rows), macros["recNoPath"])
    check("asserted paths", sum(r["asserted"] for r in graded), macros["recallN"])
    check("recovered paths", sum(r["recovered"] for r in graded), macros["recallK"])

    rob = json.load(open(os.path.join(res, f"robustness_{label}.json")))
    mut = json.load(open(os.path.join(res, f"mutation_study_{label}.json")))
    trials = rob["mutation_trials"]
    check("mutations applied (re-run vs run)", len(trials), mut["applied"])
    check("mutations caught (re-run vs run)", sum(t["caught"] for t in trials), mut["caught"])
    check("mutations caught (macro)", sum(t["caught"] for t in trials), macros["mutAllK"])
    dec = [t for t in trials if t["declared"]]
    und = [t for t in trials if not t["declared"]]
    check("declared caught/applied", f"{sum(t['caught'] for t in dec)}/{len(dec)}",
          f"{macros['mutDeclK']}/{macros['mutDeclN']}")
    check("undeclared caught/applied", f"{sum(t['caught'] for t in und)}/{len(und)}",
          f"{macros['mutUndeclK']}/{macros['mutUndeclN']}")
    check("tasks in mutation study", len({t["task"] for t in trials}), macros["mutTasks"])
    content = [t for t in trials if t["mutation"] not in ("mut_missing", "mut_wrong_name")]
    check("content-level caught/applied", f"{sum(t['caught'] for t in content)}/{len(content)}",
          f"{macros['mutContentK']}/{macros['mutContentN']}")

    # round-1 numbers, re-tallied from per-trial and per-path records
    fileset = ("mut_missing", "mut_wrong_name")
    fieldset = ("mut_drop_key", "mut_empty_cells", "mut_index_column", "mut_rename_column")
    for arm, rows, tag in (("declared", dec, "Decl"), ("undeclared", und, "Undecl")):
        c = [t for t in rows if t["mutation"] not in fileset]
        check(f"content-level {arm}", f"{sum(t['caught'] for t in c)}/{len(c)}",
              f"{macros['cont' + tag + 'K']}/{macros['cont' + tag + 'N']}")
        fl = [t for t in rows if t["mutation"] in fieldset]
        check(f"field-level {arm}", f"{sum(t['caught'] for t in fl)}/{len(fl)}",
              f"{macros['field' + tag + 'K']}/{macros['field' + tag + 'N']}")
    f = [t for t in trials if t["mutation"] in fileset]
    check("file-level caught", f"{sum(t['caught'] for t in f)}/{len(f)}", f"{macros['fileK']}/{macros['fileN']}")
    r2 = json.load(open(os.path.join(res, f"recoverability_v2_{label}.json")))
    rows2 = r2["per_task"]
    check("gold tasks / paths", f"{len(rows2)}/{sum(len(r['paths']) for r in rows2)}",
          f"{macros['gTasks']}/{macros['gPaths']}")
    for k, tag in (("basename", "Base"), ("verbatim", "Verb"), ("deriver", "Der")):
        check(f"{k} tasks / paths",
              f"{sum(all(p[k] for p in r['paths']) for r in rows2)}/{sum(p[k] for r in rows2 for p in r['paths'])}",
              f"{macros['g' + tag + 'Tasks']}/{macros['g' + tag + 'Paths']}")
    v2 = json.load(open(os.path.join(res, f"classes_v2_{label}.json")))
    ps = sum(1 for t in v2["per_task"] if "path" in t["classes"] or "schema" in t["classes"])
    check("path or schema (clean code)", ps, macros["cleanPathSchema"])
    check("verifiers with <=1 test", sum(t["n_tests"] <= 1 for t in v2["per_task"]), macros["leOneTest"])
    check("non-binary of 87", 87 - nbin, macros["nNonBinaryAll"])
    check("bound no-skill pp", f"{66.1 * 0.097:.1f}", macros["boundNoSkill"])
    check("bound skill pp", f"{49.5 * 0.122:.1f}", macros["boundSkill"])

    for stem in ("aon", "mech", "recFull", "recall", "mutAll", "mutDecl", "mutUndecl", "mutContent",
                 "clsPath", "clsSchema", "clsNumfmt", "clsComplete", "misread", "recExact", "recBroad"):
        k, n = int(macros[stem + "K"]), int(macros[stem + "N"])
        lo, hi = wilson_quadratic(k, n)
        check(f"{stem} pct / Wilson", f"{100*k/n:.0f} [{100*lo:.0f},{100*hi:.0f}]",
              f"{macros[stem + 'Pct']} [{macros[stem + 'Lo']},{macros[stem + 'Hi']}]")

    print(f"\n{fails} check(s) failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
