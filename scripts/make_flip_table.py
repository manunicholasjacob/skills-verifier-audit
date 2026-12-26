#!/usr/bin/env python3
"""Write the appendix table of all fail-to-pass pairs from
results/exp_b_flip_evidence.json, so the printed evidence and the data file
cannot diverge. Usage: python3 -I make_flip_table.py EVIDENCE_JSON OUT_TEX"""
import json
import re
import sys

ESC = {"\\": r"\textbackslash{}", "_": r"\_", "%": r"\%", "&": r"\&", "#": r"\#", "$": r"\$",
       "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "<": "$<$", ">": "$>$"}


def esc(s):
    s = re.sub(r"(^|[\s(])'", r"\1`", s)  # opening quotation marks
    return "".join(ESC.get(c, c) for c in s).replace("-", "-\\allowbreak{}").replace("/", "/\\allowbreak{}")


rows = json.load(open(sys.argv[1], encoding="utf-8"))["rows"]
model = {"opus47": "Opus", "sonnet46": "Sonnet"}
R = r">{\raggedright\arraybackslash}"
out = [r"\begin{scriptsize}", r"\setlength{\tabcolsep}{3pt}",
       r"\begin{longtable}{" + "".join(R + f"p{{{w}\\linewidth}}" for w in (0.17, 0.07, 0.07, 0.21, 0.11, 0.28)) + "}",
       r"\caption{All \tbFlips{} pairs that failed without skills and passed with them. \emph{Fired}: class from the text rules"
       r" (written after these traces were read). \emph{Rule}: where the requirement that decided the failure is written in the"
       r" April 2026 task code; a judgment (Section~\ref{sec:method}). Files are under \texttt{tasks/<task>/}.}\label{tab:flips}\\",
       r"\toprule", r"Task & Model & Fired & What failed & Rule & Evidence \\", r"\midrule", r"\endfirsthead",
       r"\toprule", r"Task & Model & Fired & What failed & Rule & Evidence \\", r"\midrule", r"\endhead"]
for t, m, k, what, rule, ev in rows:
    out.append(f"{esc(t)} & {model[m]} & {esc(k)} & {esc(what)} & {esc(rule)} & {esc(ev)} \\\\")
out += [r"\bottomrule", r"\end{longtable}", r"\end{scriptsize}"]
open(sys.argv[2], "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
print(len(rows), "rows")
