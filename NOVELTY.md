# Novelty check: SkillsBench verifier audit (24 Dec 2026)

Searched: web search (two extended queries), arXiv abstract pages, GitHub repositories (`gh search repos skillsbench`),
the SkillsBench paper itself (arXiv 2602.12670 v3 and v4, raw HTML). Semantic Scholar API returned HTTP 429 on all
five queries and was not reachable; Google Scholar was not queried directly (no API). Re-run a Scholar search for
"SkillsBench verifier" before submission.

## Closest prior work and how this paper differs

| Work | What it does | Overlap | Action taken |
|---|---|---|---|
| Zhang and Long, arXiv 2611.33943 v3 (22 Dec 2026), "What Does Skill Lift Actually Measure? A Source-Code-Level Audit and Noise-Aware Reanalysis of SkillsBench"; repo rrrrr4788/skillsbench-lift-reanalysis | Source audit of grader dependencies in 3 tasks (17% of summed lift), noise-aware loss reanalysis of 8,769 trials, skill-gating trap | Same benchmark, same question in the title. No measurement of binary rewards, mechanical assertions or contract recoverability (per abstract and README) | **Retitled** (draft title was nearly identical). Cited in intro and related work; positioned as complementary (they study trials, this studies what verifiers can distinguish) |
| Tao Dong, "SkillsBench Review", Evaluating Evals substack, 4 May 2026 | Review suggesting "some gains come from better output formatting" | States the hypothesis, does not measure it | Cited in intro as having raised the possibility |
| Qin, Yin, Wang, arXiv 2608.27487 (26 Aug 2026), Grounded Checklist Partial Credit | Judge-model partial credit on 4,455 SkillsBench trajectories; binary score hides partial progress | Overlaps recommendation 4 (partial credit) | Cited in rec 4 and related work; our rec uses deterministic CTRF fractions |
| SkillsBench v3 Appendix I (13 Mar 2026) | Programmatic failure taxonomy; missing output + specification violation about 11% of failures; skills mainly reduce "quality below threshold" failures | Cuts against a strong version of the claim | Claim **softened**: the paper now says the channel exists, the benchmark's own analysis suggests it is the smaller one, and released results cannot settle it |
| Zhu et al. arXiv 2507.02825 (ABC checklist); Yu et al. ACL 2025 (UTBoost); Tu et al. arXiv 2604.24955 (BenchGuard) | Outcome-validity audits of other agent benchmarks, mostly lenient graders | Same genre, different benchmarks and error direction | Cited in related work |
| Veritas arXiv 2611.13336; ABA arXiv 2605.26079; BenchJack arXiv 2605.12673 | Automated verifier generation or benchmark auditing | Genre only; none names SkillsBench in its abstract | Not cited (not needed); listed here so nobody re-checks |

## What is genuinely new

1. First measurement of the mechanical surface of the SkillsBench verifiers: 79 of 86 all-or-nothing (corrected 25 Dec
   from 80), and 80 of 86 whose test code matches an output-path or key/column pattern (73 after reading the 31
   single-class verifiers), with Wilson intervals, an independent classifier and leave-one-out checks.
2. For the 45 verifiers that write output paths as literal strings, the task text names every checked file in 44
   (plain text search; the in-sample deriver finds 38).
3. Version-pinned and digest-verified across v1.0, v1.1 and main, so results attach to the public release.
4. Five verifier-design changes, including a contract-only control arm, which no prior SkillsBench analysis proposes.

## What it is not

Not a measurement of how much lift is contract recovery (no agent runs). The natural follow-up is to read per-test
CTRF outcomes from the public trajectories (HuggingFace `benchflow/skillsbench-leaderboard`, large; not downloaded)
and tag tests as contract or domain.

## Round 1 update (25 Dec 2026)

- **Li, Liu, Cheng, Lyu, Guan, "Verifier Pass Is Not Skill Use"** (NeurIPS 2026 workshop "Who Verifies the Agents?",
  openreview.net/forum?id=ZuS4dBtlGa). Abstract names SkillsBench v1.1, controlled outcome mutations and mapping of
  reward-relevant assertions to task, environment or skill, for qualifying verifiers as training data. Closest prior work
  on mutation probing of SkillsBench verifiers. Cited in the intro and related work from the abstract only; **read the
  full text before submission**.
- **Zhang and Long v3, Sec. III-A** ("Grader Requirements Declared Only in Skills") measures lift from requirements the
  task does not state, with controlled grader runs on 2 tasks; 96% of runs scored exactly 0 or 1; they recommend listing
  verifier-enforced rules in the prompt and release prompt patches. Now described accurately and credited as precedent
  for Rec. 2 (built-in skills confound) and Rec. 5.
- Strict-grader audits added: Beirami et al. 2612.39507 (31% of valid solutions rejected over 20 benchmarks), Buchanan
  et al. 2611.08417 (about 30% of Terminal-Bench 2.0), Dong et al. 2607.28367 (10.7% of FAIL verdicts false negatives);
  SWE-Skills-Bench 2603.15401 (92 of 98 skills no significant effect). All checked on arXiv abstract pages.
- Priority claim narrowed: "first to quantify, across all SkillsBench verifiers, the mechanical requirements they
  enforce and how many of the files they check are named in the task instructions". The distinctive angle stated in
  the paper: stated-contract compliance lift (this paper) vs undeclared-contract disclosure lift (Zhang and Long).

## Round 2 update (26 Dec 2026)

- **Li et al. (NeurIPS 2026 workshop) corrected.** Per the full abstract on neurips.cc/virtual/2026/172973, their outcome
  mutations and assertion mapping qualify verifiers for tasks they synthesize; SkillsBench v1.1 is used only to evaluate the
  trained model (3/87 to 8/87 tasks solved). It is not prior work on auditing SkillsBench verifiers. Full text not read
  (OpenReview needs a browser login); Manu should open openreview.net/forum?id=ZuS4dBtlGa before submission.
- **Added after checking authors on arXiv or neurips.cc:** Jiang, Li, Jiang, Sui, Cheng (2612.01715); Dong, Gao, Li, Xu, Hua,
  Yang (2608.11888, SkillsBench and SWE-Skills-Bench, 125 functional failures); Qin, Yin, Wang, "Passers, Partial Solvers, and
  Early Quitters" (NeurIPS 2026 EvoRobust workshop); Xu and Wu (2605.31408); Yang and Ding (2608.23067); Li et al.
  (2609.29921, 509 task directions). Figures the review attributed to 2612.01715 (18 of 75, 24.0%) and 2608.11888 (24 of
  125, 19.2%) are not in their abstracts and are not cited.
- **New, mechanically re-derivable result:** the trace-level classification of the 31 fail-to-pass pairs (6 form or NaN, 4
  of them on unstated requirements) and the 15 of 104 failed trials matching faults documented in benchflow issue #192 and
  SkillsBench PRs #808 and #846. No prior SkillsBench analysis found reports these.

## Round 3 update (25 Dec 2026)

Headline rests on rule-based counts: 79/86 all-or-nothing, 80/86 pattern matches, 0/31 fail-to-pass pairs on a missing
file or field name, at least 15/104 documented-fault matches. New and checkable: the 31-pair evidence table, including
the dapt-intrusion-detection verifier that contradicts its own task text, and at least 10 content flips decided by rules
found only in a skill or the verifier. Not new: undeclared grader requirements as a mechanism (Zhang and Long).
