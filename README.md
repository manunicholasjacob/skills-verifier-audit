# SkillsBench verifier audit

Audit scripts and results for the SkillsBench verifier audit manuscript
(Manu Nicholas Jacob). Standard library Python only. The scripts make no model calls and run no
containers, except Experiment A, which runs the benchmark's own images. Network access is needed once, to
fetch the benchmark's release tags if the clone lacks them.

Three parts: a census of the v1.1 verifiers, a run of the official verifiers on correct outputs with one
change of form (Experiment A), and a split of the gain from skills in public runs into form and content
failures (Experiment B, two models, used to write the text rules; Experiment C, seven models). The plans are
`PREREG_A.md`, `PREREG_B.md` and `PREREG_C.md`, with their amendments and the commit times in `git log`.

## What is audited

SkillsBench v1.1 (git tag `v1.1`, commit
`b63b7b2850226b6aa4fb5929a8c1ac7bc4d9a6af`, released 14 June 2026, tag moved to this commit on 16 June 2026, Apache-2.0),
https://github.com/benchflow-ai/skillsbench . The extracted snapshot matches all
87 per-task content digests pinned in the benchmark's own `registry.json`
(`results/digests_v1.1.txt`). The same analysis is repeated on v1.0 (tag
`v1.0`, commit `14f3396`, 87 of 87 digests match) and on `main` at `c4fd665`
(9 Dec 2026, the latest commit on 23 Dec 2026). Every headline count is
identical across the three (`results/compare_versions.txt`). This is expected: the
verifiers are unchanged after v1.1. The v1.0 test files are the same apart from directory names, and a few
of its shell scripts differ (a CTRF plugin version, a build-job limit, CTRF file names, comments).

## Scripts

| script | measures |
|---|---|
| `scripts/coverage_analysis.py` | reward type per verifier; assertion classes (path, schema, numeric format, completeness) |
| `scripts/recoverability.py` | whether the output paths a verifier asserts can be derived from `task.md` alone |
| `scripts/mutation_study.py` | whether a contract derived from task text catches synthetic mechanical output mistakes |
| `scripts/robustness.py` | Wilson and task-clustered bootstrap intervals, an independent reward classifier, leave-one-pattern-out, alternative matching rules, leave-one-mutation-type-out |
| `scripts/assertion_classes_v2.py` | assertion classes on executable test code only (comments, docstrings, prints and assert messages removed), per test function, with a seeded precision-check sample |
| `scripts/recoverability_v2.py` | whether `task.md` names each file the verifier checks (verbatim path, file name, or in-sample deriver), with extraction fixes |
| `scripts/verify_numbers.py` | a second computation of every number of the census and Experiment B, sharing no classification code with the audit |
| `scripts/verify_digests.py` | snapshot content identity against `registry.json` |
| `scripts/adapt_v10.py` | lays v1.0 out in the v1.1 shape |
| `scripts/compare_versions.py` | cross-version identity check |
| `scripts/make_numbers.py` | writes `results/numbers.tex` for the manuscript |
| `vendor/derive_contract.py`, `vendor/check_deliverable.py` | the contract deriver and checker under test (github.com/manunicholasjacob/skill-lift, MIT, commit 009f4ce; developed on these SkillsBench tasks, so in-sample) |

`results/hand_audit_v1.1.md` (the file name is historical) and `results/test_tags_handcheck.md` hold the
precision checks.

## Provenance of judgments

Every judgment in the census and in Experiment B that is not a fixed rule (the precision samples, the reading of
single-hit verifiers, the per-test labels in `results/test_labels_hand.json`, and whether a task states a
requirement in `results/exp_b_trace_stated.json`) was made by a large language model (Claude Opus 5.5, model identifier
`claude-opus-5-5`, Anthropic, between 24 and 26 December 2026 UTC, as the session record shows) reading the
verifier source and task text; each judgment was made once and no second reader checked it. The file
name `test_labels_hand.json` is historical, and the commit message of 6ecb6c1 ("blind hand labels") is
wrong in the same way: those labels were made by the model. So is the line "Single rater (the author)" in
the version of `results/test_tags_handcheck.md` in commit 5dd674a: the model did that check too. The trace-level analysis
(`scripts/exp_b_trace.py`) uses fixed text rules that were written after the 31 fail-to-pass pairs had
been read; it can be re-run on the trial records, and `scripts/exp_b_trace_verify.py` repeats the count
with separate code. The 31-pair evidence table is `results/exp_b_flip_evidence.json`, printed in the
paper's supplement by `scripts/make_flip_table.py`.

## Experiment B (public trial records)

    python3 -I scripts/exp_b_ctrf.py DATA_DIR results/test_labels_hand.json results/exp_b_hand.json
    python3 -I scripts/exp_b_fired.py DATA_DIR results/exp_b_fired.json
    python3 -I scripts/exp_b_trace.py DATA_DIR results/exp_b_fired.json results/test_labels_hand.json results/exp_b_trace.json
    python3 -I scripts/exp_b_trace_verify.py DATA_DIR
    python3 -I scripts/exp_b_missing_name.py results/exp_b_trace.json
    python3 -I scripts/exp_b_flow.py DATA_DIR

DATA_DIR holds `verifier/ctrf.json`, `verifier/reward.txt`, `result.json` and `config.json` for every trial in
the Hugging Face dataset `benchflow/skillsbench-trajectories-apr2026`, revision 841dfc7 (18 MB). The trial
data are untrusted: run with `-I` and keep scripts outside the data folder.

## Experiment A (altered outputs, official v1.1 verifiers)

Run `scripts/run_all.sh` first; it creates `snapshots/`, which the runner needs. To repeat our counts use
`results/exp_a_runs` as RUN_DIR. The runner writes `results/exp_a/TASK.tsv`; for a recount of new runs move each
file into a folder of its own.

    bash scripts/exp_a_run.sh TASK                              # one task, needs Docker
    python3 -I scripts/exp_a_score.py RUN_DIR results/exp_a_stated_labels.json results/exp_a.json
    python3 -I scripts/exp_a_recount.py RUN_DIR results/exp_a.json

`scripts/exp_a_mutate.py` holds the changes. The raw rewards are in `results/exp_a_runs/`. The labels in
`results/exp_a_stated_labels.json` (does `task.md` state the requirement) were made by `claude-opus-5-6` on
1 January 2027, before any altered output was run.

## Experiment C (seven models, public leaderboard runs)

    python3 -I scripts/fetch_exp_c.py results/exp_c_files.txt DATA_DIR              # download, about 8,500 small files
    python3 -I scripts/exp_c.py DATA_DIR FULL_JSON              # planned text rules
    python3 -I scripts/exp_c_recount.py DATA_DIR results/exp_c_files.txt OUT_JSON   # second implementation
    python3 -I scripts/exp_c_label.py FULL_JSON results/exp_c_labels results/exp_c_label.json results/exp_c_labels/third.json
    python3 -I scripts/exp_c_label_recount.py DATA_DIR          # second implementation
    python3 -I scripts/exp_c_more.py FULL_JSON results/exp_c_labels results/exp_c_no_report.tsv snapshots/v1.1/tasks results/exp_c_more.json

DATA_DIR holds the per-test reports, rewards and configurations of 14 directories of the Hugging Face dataset
`benchflow/skillsbench-leaderboard`, revision f104580. `results/exp_c.json` is the registered estimate.
Quoted statements and error lines in it are cut at 160 characters and e-mail addresses and phone numbers are masked
(`scripts/trim_exp_c.py`); the same was applied afterwards to the four earlier commits that hold this file.
`results/exp_c_sample/` is the blind accuracy sample, which showed that the text rules miss form failures.
`results/exp_c_labels/` holds the labels of all 988 distinct failures by `claude-opus-5-6` (A, and the third
reading) and `claude-sonnet-5-6` (B), made on 1 January 2027 after the registered result was known.
`results/exp_c_label.json` is the estimate from those labels. `results/exp_c_more.json` holds the analyses of
Amendment 2 in `PREREG_C.md` (rate of form failures among runs without a content failure, types of form failure,
runs without a report, variations). Its labels of failure types are in `results/exp_c_labels/types/`, made by the same
two models on the same day. `results/exp_c_no_report.tsv` lists the 779 runs without a per-test report with their rewards,
read from the `result.json` of each run in the same dataset and revision.
`scripts/make_numbers_ac.py`, `make_more_ac.py` and `make_tables_ac.py` write the numbers and tables of the paper.

## Reproduce

    scripts/run_all.sh /path/to/skillsbench-clone

About five minutes on a laptop. The last step prints every number of the census and of Experiment B next to its
second computation and exits non-zero on any mismatch. The numbers of Experiments A and C are checked by
`exp_a_recount.py`, `exp_c_recount.py` and `exp_c_label_recount.py`. Benchmark snapshots go to `snapshots/`
(not committed; rebuilt from the pinned tags).
