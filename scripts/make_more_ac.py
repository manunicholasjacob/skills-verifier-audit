#!/usr/bin/env python3
"""LaTeX macros and tables for Amendment 2. Usage: make_more_ac.py A_JSON MORE_JSON OUT_DIR"""
import json
import os
import sys

A, R = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:3])
PL = json.load(open(os.path.join(os.path.dirname(sys.argv[2]), "exp_c.json"), encoding="utf-8"))
OUT, M = sys.argv[3], {}


def fmt(x, d=0):
    s = f"{100 * x:.{d}f}"
    return s.lstrip("-") if float(s) == 0 else s.replace("-", "$-$")


def put(n, v, d=0):
    M[n], M[n + "Lo"], M[n + "Hi"] = fmt(v[0], d), fmt(v[1][0], d), fmt(v[1][1], d)


def write(name, text):
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")


# RQ2 breakdown
F = [r for r in A["rows"] if r["stated"]]
HARD = ("mut_wrong_name", "mut_key_drift", "mut_wrap", "mut_rename_column")
for n, f in (("aHard", lambda r: r["mut"] in HARD), ("aSoft", lambda r: r["mut"] not in HARD),
             ("aJson", lambda r: r["file"].endswith("json")), ("aTab", lambda r: not r["file"].endswith("json")),
             ("aNoName", lambda r: r["mut"] != "mut_wrong_name")):
    s = [r["fail"] for r in F if f(r)]
    M[n + "K"], M[n + "N"], M[n + "Pct"] = sum(s), len(s), fmt(sum(s) / len(s))
assert M["aHardK"] == M["aHardN"] and len(F) == A["primary_form_only"]["n"]
# RQ3
C = R["conditional"]
put("mCw", C["rate_without"]), put("mCi", C["rate_with"]), put("mCd", C["fall"], 1), put("mSh", C["share_of_gain"])
M["mShF"], M["mShL"] = fmt(C["share_form_first"][0]), fmt(C["share_form_last"][0])
M["mOkWo"], M["mOkWi"] = fmt(C["content_ok_without"][0]), fmt(C["content_ok_with"][0])
P = R["pooled_counts"]
for a, s in (("without", "Wo"), ("with", "Wi")):
    n = sum(P[a].values())
    M["mFoPct" + s], M["mBoth" + s] = fmt(P[a]["form"] / n, 1), R["both_form_and_content"][a]
    M["mCon" + s], M["mBug" + s] = P[a]["content"] - R["both_form_and_content"][a], P[a]["bug_match"]
    M["mHi" + s] = R["could_hide"]["counts"][a]
    g = R["guide"]["counts"][a]
    M["mGPct" + s] = fmt((P[a]["pass"] + g) / n, 1)
    M["mNfPct" + s] = fmt((P[a]["pass"] + R["guide_no_file"]["counts"][a]) / n, 1)
    for k, m in (("no_file", "Nf"), ("missing_part", "Mp"), ("name", "Nm"), ("type_format", "Tf"), ("content", "Ct"), ("several", "Sv")):
        M["mT" + m + s] = R["types"]["runs"][a].get(k, 0)
put("mHd", R["could_hide"]["hide"]["drop"], 1), put("mVd", R["could_hide"]["not_hide"]["drop"], 1), put("mVS", R["could_hide"]["not_hide"]["S"])
put("mWS", R["wide"]["S"])
M["mJuneN"] = R["june_reports"][0]
M["mOldN"] = f'{sum(sum(P[a].values()) for a in P) - R["june_reports"][0]:,}'.replace(",", "{,}")
put("mJuS", R["without_june"]["S"])
M["mStK"], M["mStN"] = (f"{x:,}".replace(",", "{,}") for x in R["statements_in_v11"])
M["mAllRuns"] = f'{R["all_runs"]["runs"]:,}'.replace(",", "{,}")
M["mNrN"] = sum(R["no_report"][a]["runs"] for a in P)
X = R["all_runs"]["form"]
M["mAllCells"], M["mAllTasks"], M["mAllGain"] = X["cells"], X["tasks"], fmt(X["gain"][0], 1)
put("mAllS", X["S"]), put("mUnS", R["all_runs"]["unclassified"]["S"])
M["mDoS"], M["mDiS"] = fmt(R["disputed_form_without"]["S"][0]), fmt(R["disputed_form_with"]["S"][0])
T = R["types"]
M["mTyItems"], M["mTyAgree"], M["mTyKappa"] = T["items"], fmt(T["agreement_and_kappa"][0]), f'{T["agreement_and_kappa"][1]:.2f}'
M["mTyOut"] = T["of_form_items"].get("content", 0) + T["of_form_items"].get("unclear", 0)
for n, k in (("mG", "guide"), ("mN", "guide_no_file"), ("mP", "guide_no_file_part")):
    put(n + "S", R[k]["S"]), put(n + "Cd", R["conditional_" + k]["fall"], 1)
    put(n + "Cw", R["conditional_" + k]["rate_without"]), put(n + "Ci", R["conditional_" + k]["rate_with"])
    M[n + "Gain"] = fmt(R[k]["gain"][0] - R[k]["drop"][0], 1)
M["mRfGain"] = fmt(PL["primary"]["lift"] - PL["primary"]["numerator"], 1)
put("mBS", R["guide_both"]["S"]), put("mBCd", R["conditional_guide_both"]["fall"], 1)
M["mBadd"] = sum(T["added_by_guide"].values())
M["mWpN"], M["mWpGN"] = R["within_pairs"]["pairs"], R["within_pairs_guide"]["pairs"]
put("mWp", R["within_pairs"]["fall"], 1), put("mWpG", R["within_pairs_guide"]["fall"], 1)
q = R["pass_rate_ratio"]
M["mRaS"], M["mRaF"], M["mRaG"] = (f"{x:.2f}" for x in (q["strict"][0], q["forgiven"][0], R["pass_rate_ratio_guide"]["forgiven"][0]))
M["mRaP"] = f'{R["pass_rate_ratio_rules"]["forgiven"][0]:.2f}'
M["mDiN"] = R["disputed_form_items"]
M["mEaGain"], M["mEoGain"] = fmt(R["gain_exp_a_tasks"]["gain"][0], 1), fmt(R["gain_other_tasks"]["gain"][0], 1)
put("mPm", [PL["missing_only"]["S"], PL["missing_only"]["S95"]])
put("mPn", [PL["sensitivity_no_report_as_failure"]["S"], PL["sensitivity_no_report_as_failure"]["S95"]])
for a, s in (("without", "Wo"), ("with", "Wi")):
    M["mPf" + s], M["mPx" + s] = PL["form_share_of_failures"][a]
M["mFlips"], M["mFlipsF"], M["mFlipsT"] = R["flips"]["pairs"], R["flips"]["form_only"], len(R["flips"]["form_only_tasks"])
M["mGwR"], M["mGwL"] = (fmt(R["gain_weighted_form_share"][k]) for k in ("rules", "labels"))
M["mOffer"] = fmt(R["offer_letter_points"][0], 1)
assert R["offer_letter_points"][0] == R["offer_letter_points"][1]
M["mPartial"], M["mRwGain"] = R["partial_reward_passes"], fmt(R["reward_rule_gain"][0], 1)
M["mChA"], M["mChB"] = R["label_changes"]["0.1"], R["label_changes"]["0.25"]
write("numbers_more.tex", "% generated by scripts/make_more_ac.py; do not edit\n" + "\n".join(f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in sorted(M.items())))

rows = []
for k, lab in (("no_file", "Missing file"), ("missing_part", "Missing or empty part"), ("name", "Wrong name"),
               ("type_format", "Wrong type or format"), ("content", "Content by the guide"), ("several", "More than one of these")):
    top = ", ".join(f"{t} ({n})" for t, n in T["top_tasks"][k][:2])
    c3 = T["top_tasks"][k][:3]
    if len(c3) == 3 and c3[1][1] == c3[2][1]:
        top = f"{c3[0][0]}, {c3[1][0]}, {c3[2][0]} ({c3[0][1]} each)"
        assert c3[0][1] == c3[2][1]
    rows.append(f'{lab} & {T["runs"]["without"].get(k, 0)} & {T["runs"]["with"].get(k, 0)} & {top} \\\\')
for a in P:
    assert sum(T["runs"][a].values()) == P[a]["form"] and not T["runs"][a].get("unclear"), a
write("types_table.tex", "\n".join(["\\begin{tabular}{lrr>{\\raggedright\\arraybackslash}p{6.6cm}}", "\\toprule", "Type & Without skills & With skills & Tasks with most runs \\\\", "\\midrule",
                                   *rows, "\\bottomrule", "\\end{tabular}"]))


def iv(v, d):
    return f"{fmt(v[0], d)} ({fmt(v[1][0], d)} to {fmt(v[1][1], d)})"


L = [("Main labelled estimate", R["labelled"], C), ("First model's labels only", R["reader_A"], R["conditional_reader_A"]),
     ("Second model's labels only", R["reader_B"], R["conditional_reader_B"]),
     ("Form items that the guide calls content moved to content", R["guide"], R["conditional_guide"]),
     ("\\quad and missing files as content", R["guide_no_file"], R["conditional_guide_no_file"]),
     ("\\quad and missing parts as content", R["guide_no_file_part"], R["conditional_guide_no_file_part"]),
     ("Guide applied in both directions", R["guide_both"], R["conditional_guide_both"]),
     ("Without the runs of June 2026", R["without_june"], R["conditional_without_june"]),
     ("Pairs with three or more runs per condition", R["three_runs"], R["conditional_three_runs"]),
     ("Runs weighted equally", R["runs_equal"], None),
     ("Tasks whose failing statements all occur in the v1.1 verifiers", R["same_statements"], None),
     ("Disputed items form without, content with skills", R["disputed_form_without"], None),
     ("Disputed items content without, form with skills", R["disputed_form_with"], None),
     ("Any failing test on form counts as form", R["wide"], None),
     ("Runs without a report added", X, None)]
o = ["\\begin{table}[ht]\\centering\\footnotesize", "\\caption{Variations of the labelled estimate. Gain and drop in percentage points, $S$ in \\%, "
     "conditional fall: fall in the share of runs that fail on form among runs without content failure or fault, in points; blank where not computed. 95\\% "
     "task-clustered intervals in parentheses. The first two rows agree because no run changes its class between these two sets of labels.}\\label{tab:vary}",
     "\\begin{tabular}{p{5.4cm}rrrr}\\toprule", "Variation & Gain & Drop in form failures & $S$ & Conditional fall \\\\\\midrule"]
assert R["reader_A"] == R["labelled"]
main_row = "\\cLForm{} (\\cLFormLo{} to \\cLFormHi) & \\cLS{} (\\cLSLo{} to \\cLSHi)"  # the bootstrap of Amendment 1, as in the paper
for n, s, c in L:
    if s in (R["labelled"], R["reader_A"]):
        o.append(f"{n} & \\cLLift & {main_row} & {iv(c['fall'], 1)} \\\\")
        continue
    o.append(f"{n} & " + (f"{fmt(s['gain'][0], 1)} & {iv(s['drop'], 1)} & {iv(s['S'], 0)}" if s else " & & ") + " & " + (iv(c["fall"], 1) if c else "") + " \\\\")
o += ["\\bottomrule\\end{tabular}\\end{table}"]
write("vary_table.tex", "\n".join(o))
print(len(M))
