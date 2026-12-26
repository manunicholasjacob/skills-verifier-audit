#!/usr/bin/env python3
"""Write numbers.tex: one LaTeX macro per number quoted in the manuscript,
read straight from the result files, so no number is typed by hand.

Usage: python3 make_numbers.py RESULTS_DIR LABEL OUT_TEX
"""
import json
import os
import sys


def wilson_ci(k, n, z=1.959964):
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / den
    return c - h, c + h


def pct(p):
    return f"{100 * p:.0f}"


def main(res, label, out):
    cov = json.load(open(os.path.join(res, f"coverage_analysis_{label}.json")))
    rec = json.load(open(os.path.join(res, f"recoverability_{label}.json")))
    mut = json.load(open(os.path.join(res, f"mutation_study_{label}.json")))
    rob = json.load(open(os.path.join(res, f"robustness_{label}.json")))
    m = {}

    def prop(name, d, boot=None):
        m[name + "K"] = d["k"]
        m[name + "N"] = d["n"]
        m[name + "Pct"] = pct(d["p"])
        m[name + "Lo"] = pct(d["wilson95"][0])
        m[name + "Hi"] = pct(d["wilson95"][1])
        if boot:
            m[name + "BootLo"] = pct(boot[0])
            m[name + "BootHi"] = pct(boot[1])

    R1 = rob["R1"]
    m["nVerifiers"] = cov["total_verifiers"]
    m["nPartial"] = cov["partial_reward"]
    m["nGraded"] = cov["graded_reward"]
    prop("aon", R1["all_or_nothing"])
    prop("mech", R1["any_mechanical"])
    for c in ("path", "schema", "numfmt", "complete"):
        prop("cls" + c.capitalize(), R1["class_" + c])
    prop("recFull", R1["fully_recovered"])
    m["recPartly"] = rec["partly_recovered"]
    m["recNone"] = rec["not_recovered"]
    m["recNoPath"] = rec["verifiers_without_output_paths"]
    prop("recall", R1["path_recall"], rob["R4"]["primary"]["path_recall_cluster_boot95"])
    prop("misread", R1["inputs_misread"])
    R4 = rob["R4"]
    prop("recExact", R4["exact_full_path_only"]["tasks"])
    prop("recNoEnv", R4["no_environment_exclusion"]["tasks"])
    prop("recBroad", R4["broad_path_extractor"]["tasks"])
    R5 = rob["R5"]
    prop("mutAll", R5["all"], R5["all"]["cluster_boot95"])
    prop("mutDecl", R5["declared"], R5["declared"]["cluster_boot95"])
    prop("mutUndecl", R5["undeclared"], R5["undeclared"]["cluster_boot95"])
    m["mutTasks"] = R5["all"]["n_tasks"]
    m["mutDeclTasks"] = R5["declared"]["n_tasks"]
    m["mutUndeclTasks"] = R5["undeclared"]["n_tasks"]
    m["mutDiffLo"] = pct(R5["declared_minus_undeclared_cluster_boot95"][0])
    m["mutDiffHi"] = pct(R5["declared_minus_undeclared_cluster_boot95"][1])
    prop("mutContent", rob["R6"]["content_level_only"])
    m["mutLooMin"] = pct(rob["R6"]["min"])
    m["mutLooMax"] = pct(rob["R6"]["max"])
    R3 = rob["R3"]
    m["pathDropMin"] = R3["path"]["min_after_dropping_one_pattern"]
    mins = R3["any_mechanical_if_one_class_removed"]
    m["mechDropMin"] = min(mins.values())
    m["mechNoNumfmt"] = mins["numfmt"]
    m["indepAgree"] = rob["R2"]["agreement_with_primary"].split("/")[0]
    m["bootReps"] = rob["bootstrap_reps"]
    bym = mut["by_mutation"]
    m["mutEmptyK"] = bym["mut_empty_cells"]["caught"]
    m["mutEmptyN"] = bym["mut_empty_cells"]["applied"]
    m["mutIndexK"] = bym["mut_index_column"]["caught"]
    m["mutIndexN"] = bym["mut_index_column"]["applied"]

    # round-1 additions
    m["nNonBinaryAll"] = 87 - cov["binary_reward"]
    m["nNonBinaryPy"] = cov["total_verifiers"] - cov["binary_reward"]
    v2 = json.load(open(os.path.join(res, f"classes_v2_{label}.json")))
    cc = v2["class_counts_clean"]
    for c in ("path", "schema", "numfmt", "complete"):
        m["cleanCls" + c.capitalize()] = cc[c]
    m["cleanAny"] = v2["any_mechanical_clean"]
    m["cleanAnyNoNumfmt"] = v2["any_mechanical_clean_excl_numfmt"]
    P = v2["per_task"]
    m["cleanPathSchema"] = sum(1 for t in P if {"path", "schema"} & set(t["classes"]))
    m["leOneTest"] = v2["verifiers_le1_test"]
    m["totalTests"] = v2["total_tests"]
    m["testsMech"] = v2["tests_with_mechanical_excl_numfmt"]
    sh = v2["share_tests_mechanical_excl_numfmt"]
    m["testShareMed"] = pct(sh["median"])
    m["testShareQone"] = pct(sh["q1"])
    m["testShareQthree"] = pct(sh["q3"])
    r2 = json.load(open(os.path.join(res, f"recoverability_v2_{label}.json")))
    m["gTasks"] = r2["tasks"]
    m["gPaths"] = r2["paths"]
    m["gBaseTasks"] = r2["tasks_all_basename"]
    m["gBasePaths"] = r2["paths_basename"]
    m["gVerbTasks"] = r2["tasks_all_verbatim"]
    m["gVerbPaths"] = r2["paths_verbatim"]
    m["gDerTasks"] = r2["tasks_all_deriver"]
    m["gDerPaths"] = r2["paths_deriver"]
    ip = r2["with_files_edited_in_place"]
    m["gInpTasks"], m["gInpBaseTasks"] = ip["tasks"], ip["tasks_all_basename"]
    m["gInpAdded"] = ip["tasks"] - r2["tasks"]
    m["gBasePct"] = pct(r2["tasks_all_basename"] / r2["tasks"])
    m["gVerbPct"] = pct(r2["tasks_all_verbatim"] / r2["tasks"])
    m["gDerPct"] = pct(r2["tasks_all_deriver"] / r2["tasks"])
    lo, hi = wilson_ci(r2["tasks_all_basename"], r2["tasks"])
    m["gBaseLo"], m["gBaseHi"] = pct(lo), pct(hi)
    for key, k_, n_ in (("cleanPathSchema", m["cleanPathSchema"], cov["total_verifiers"]),
                        ("gVerb", r2["tasks_all_verbatim"], r2["tasks"]),
                        ("gDer", r2["tasks_all_deriver"], r2["tasks"])):
        lo, hi = wilson_ci(k_, n_)
        m[key + "Lo"], m[key + "Hi"] = pct(lo), pct(hi)
    m["cleanPathSchemaPct"] = pct(m["cleanPathSchema"] / cov["total_verifiers"])
    arm = rob["R5b_content_by_arm"]
    for a_, tag in (("declared", "Decl"), ("undeclared", "Undecl")):
        c = arm[a_]["content"]
        m["cont" + tag + "K"], m["cont" + tag + "N"] = c["k"], c["n"]
        m["cont" + tag + "Pct"] = pct(c["p"])
        m["cont" + tag + "Lo"], m["cont" + tag + "Hi"] = pct(c["wilson95"][0]), pct(c["wilson95"][1])
        bt = arm[a_]["by_type"]
        fl = [k for k in ("mut_drop_key", "mut_empty_cells", "mut_index_column", "mut_rename_column") if k in bt]
        m["field" + tag + "K"] = sum(bt[k]["caught"] for k in fl)
        m["field" + tag + "N"] = sum(bt[k]["applied"] for k in fl)
        m["empty" + tag + "N"] = bt.get("mut_empty_cells", {}).get("applied", 0)
    m["fileK"] = arm["declared"]["file"]["k"] + arm["undeclared"]["file"]["k"]
    m["fileN"] = arm["declared"]["file"]["n"] + arm["undeclared"]["file"]["n"]
    ub = arm["undeclared"]["by_type"]
    m["undeclSci"] = ub["mut_scientific"]["caught"]
    m["undeclWrap"] = ub["mut_wrapper"]["caught"]
    m["renameK"] = mut["by_mutation"]["mut_rename_column"]["caught"]
    m["renameN"] = mut["by_mutation"]["mut_rename_column"]["applied"]

    eb_path = os.path.join(res, "exp_b_hand.json")
    if os.path.exists(eb_path):
        eb = json.load(open(eb_path))
        m["ebCtrf"] = eb["n_with_ctrf"]
        m["ebUnmatched"] = eb["unmatched_trials"]
        for lab, tag in (("primary_mixed_as_domain", "P"), ("sensitivity_mixed_as_contract", "S")):
            part = eb[lab]
            for k, short in (("contract_only_share_failed_without", "Wo"), ("contract_only_share_failed_with", "Wi"),
                             ("flips", "Fl")):
                d = part[k]
                m[f"eb{tag}{short}K"], m[f"eb{tag}{short}N"] = d["k"], d["n"]
                m[f"eb{tag}{short}Pct"] = pct(d["p"])
                m[f"eb{tag}{short}Lo"], m[f"eb{tag}{short}Hi"] = pct(d["cluster_boot95"][0]), pct(d["cluster_boot95"][1])
                m[f"eb{tag}{short}Tasks"] = d["n_tasks"]
        lab_ = json.load(open(os.path.join(res, "test_labels_hand.json")))["tags"]
        from collections import Counter
        cnt = Counter(v for t in lab_.values() for v in t.values())
        m["ebLabContract"], m["ebLabDomain"], m["ebLabMixed"] = cnt["contract"], cnt["domain"], cnt["mixed"]
        m["ebLabTotal"] = sum(cnt.values())

    sh_path = os.path.join(res, "classes_v2_single_hit_check.json")
    if os.path.exists(sh_path):
        shc = json.load(open(sh_path))
        assert shc["pattern_count"] == m["cleanPathSchema"]
        m["cleanPathSchemaChecked"] = m["cleanPathSchema"] - len(shc["not_output_checks"])
        m["singleHitRemoved"] = len(shc["not_output_checks"])
        lo, hi = wilson_ci(m["cleanPathSchemaChecked"], cov["total_verifiers"])
        m["cleanPathSchemaCheckedLo"], m["cleanPathSchemaCheckedHi"] = pct(lo), pct(hi)
        m["cleanPathSchemaCheckedPct"] = pct(m["cleanPathSchemaChecked"] / cov["total_verifiers"])
    tr_path = os.path.join(res, "exp_b_trace.json")
    if os.path.exists(tr_path):
        tr = json.load(open(tr_path))
        st = json.load(open(os.path.join(res, "exp_b_trace_stated.json")))["rows"]
        m["tbFailed"] = tr["failed_trials"]
        m["tbBug"] = tr["failed_by_kind"]["bug_match"]
        m["tbBugNo"], m["tbBugWith"] = tr["bug_match_by_arm"]["without"], tr["bug_match_by_arm"]["with"]
        m["tbFlips"] = tr["flips"]
        fk = tr["flips_by_kind"]
        m["tbFlipBug"], m["tbFlipContent"], m["tbFlipNan"], m["tbFlipForm"] = fk["bug_match"], fk["content"], fk["nan_value"], fk["form"]
        f = tr["flips_form_or_nan"]
        m["tbFormK"], m["tbFormPct"] = f["k"], pct(f["k"] / f["n"])
        m["tbFormWLo"], m["tbFormWHi"] = pct(f["wilson95"][0]), pct(f["wilson95"][1])
        m["tbFormBLo"], m["tbFormBHi"] = pct(f["cluster_boot95"][0]), pct(f["cluster_boot95"][1])
        m["tbFormTasks"] = f["n_tasks"]
        m["tbStated"] = sum(r["where"] == "task" for r in st)
        m["tbSupplied"] = sum(r["where"] == "supplied_file" for r in st)
        m["tbUnstated"] = sum(r["where"] == "neither" for r in st)
        mn = json.load(open(os.path.join(res, "exp_b_missing_name.json")))
        m["tbMissFlips"] = mn["flips_path"] + mn["flips_name"]
        m["tbMissPath"] = len(mn["path"])
        m["tbMissName"] = len(mn["name"])
        lo, hi = wilson_ci(0, tr["flips"])
        m["tbMissHi"] = pct(hi)
        ev = json.load(open(os.path.join(res, "exp_b_flip_evidence.json")))["rows"]
        content = [r for r in ev if r[2] == "content"]
        m["tbContentAbsent"] = sum(r[4] in ("skill only", "verifier only (inferred)") for r in content)
        m["tbContentInferred"] = sum(r[4] == "verifier only (inferred)" for r in content)
        m["tbContentPartly"] = sum("partly" in r[4] for r in content)
        m["tbContentTask"] = sum(r[4] == "task" for r in content)
        m["tbContentNA"] = sum(r[4] == "not assessed" for r in content)
        m["tbNotAssessed"] = sum(r[4] == "not assessed" for r in ev)
        m["tbAssessed"] = len(ev) - m["tbNotAssessed"]
        m["tbLocated"] = sum(r[4] not in ("not assessed", "documented fault", "key disputed") for r in ev)
        m["tbReverse"] = tr["reverse_pairs"]
        m["tbReverseContent"] = tr["reverse_by_kind"]["content"]
        x = tr["flips_excl_bug"]
        m["tbExclK"], m["tbExclN"] = x["k"], x["n"]
        lo, hi = wilson_ci(m["ebPFlK"], m["ebPFlN"])
        m["ebPFlWLo"], m["ebPFlWHi"] = pct(lo), pct(hi)

    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("%% generated by scripts/make_numbers.py from results/*_%s.json; do not edit\n" % label)
        for k in sorted(m):
            fh.write("\\newcommand{\\%s}{%s}\n" % (k, m[k]))
    print(f"{len(m)} macros -> {out}")


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
