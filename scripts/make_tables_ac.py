#!/usr/bin/env python3
"""Supplement tables. Usage: make_tables_ac.py A_JSON LABEL_JSON OUT_DIR"""
import json
import os
import sys

A, L = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:3])
PL = json.load(open(os.path.join(os.path.dirname(sys.argv[2]), "exp_c.json"), encoding="utf-8"))
NAME = {"anthropic-claude-haiku-4-5-20251001": "Claude Haiku 4.5", "anthropic-claude-sonnet-4-5-20250929": "Claude Sonnet 4.5",
        "anthropic-claude-opus-4-5-20251101": "Claude Opus 4.5", "anthropic-claude-opus-4-6": "Claude Opus 4.6",
        "openai-gpt-5.2-codex": "GPT-5.2-Codex", "google-gemini-3-flash-preview": "Gemini 3 Flash",
        "google-gemini-3-pro-preview": "Gemini 3 Pro"}


def f(v, ci, dec=1):
    s = [f"{100 * x:.{dec}f}" for x in (v, *ci)]
    s = [x.lstrip("-") if float(x) == 0 else x.replace("-", "$-$") for x in s]
    return f"{s[0]} ({s[1]} to {s[2]})"


o = ["\\begin{table}[ht]\\centering\\small", "\\caption{Gain from skills by model, every distinct failure labelled. Percentage points with "
     "task-clustered 95\\% intervals. A negative drop means the class became more common with skills.}\\label{tab:models}",
     "\\begin{tabular}{lrrrr}\\toprule", "Model & Tasks & Gain & Drop in content failures & Drop in form failures \\\\\\midrule"]
for k, n in NAME.items():
    d = L["by_model"][k]
    o.append(f"{n} & {d['tasks']} & {f(d['lift'], d['lift95'])} & {f(*d['drops']['content'])} & {f(*d['drops']['form'])} \\\\")
o += ["\\bottomrule\\end{tabular}\\end{table}"]
open(os.path.join(sys.argv[3], "model_table.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(o) + "\n")

o = ["\\begin{table}[ht]\\centering\\small", "\\caption{Gain from skills by model with the planned text rules. Drops in percentage points, $S$ in \\%, "
     "with task-clustered 95\\% intervals. Form failures include unreadable values.}\\label{tab:modelsplan}",
     "\\begin{tabular}{lrrr}\\toprule", "Model & Gain & Drop in form failures & $S$ \\\\\\midrule"]
for k, n in NAME.items():
    d = PL["by_model"][k]
    o.append(f"{n} & {f(d['lift'], d['lift95'])} & {f(d['numerator'], d['numerator95'])} & {f(d['S'], d['S95'], 0)} \\\\")
o += ["\\bottomrule\\end{tabular}\\end{table}"]
open(os.path.join(sys.argv[3], "model_table_plan.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(o) + "\n")

COL = [("mut_wrong_name", "name"), ("mut_key_drift", "keys"), ("mut_wrap", "wrapped"), ("mut_number_strings", "strings"),
       ("mut_rename_column", "renamed"), ("mut_index_column", "index"), ("mut_scientific_same", "scientific")]
by = {}
for r in A["rows"]:
    by.setdefault(r["task"], {})[r["mut"]] = r
o = ["\\begin{scriptsize}\\setlength{\\tabcolsep}{4pt}\\begin{longtable}{ll" + "c" * len(COL) + "}",
     "\\caption{Official v1.1 verifier on correct outputs with one change of form: R rejected (reward below 1), A accepted, "
     "blank where the change does not apply. Columns follow the order of Table 2 of the paper. Every unchanged rewrite was accepted.}\\label{tab:tasksA}\\\\\\toprule",
     "Task & File & " + " & ".join(c for _, c in COL) + " \\\\\\midrule\\endhead"]
for t, m in sorted(by.items()):
    fn = os.path.basename(next(iter(m.values()))["file"]).replace("_", "\\_")
    o.append(f"{t} & \\texttt{{{fn}}} & " + " & ".join(("R" if m[k]["fail"] else "A") if k in m else "" for k, _ in COL) + " \\\\")
o.append("\\bottomrule\\end{longtable}\\end{scriptsize}")
open(os.path.join(sys.argv[3], "taskA_table.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(o) + "\n")
