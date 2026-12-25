# SkillsBench verifier audit

Audit scripts and results for the SkillsBench verifier audit manuscript
(Manu Nicholas Jacob). Standard library Python only; no model calls and no
containers. Network access is needed once, to fetch the benchmark's release tags if the
clone lacks them.

## What is audited

SkillsBench v1.1 (git tag `v1.1`, commit
`b63b7b2850226b6aa4fb5929a8c1ac7bc4d9a6af`, released 14 June 2026, Apache-2.0),
https://github.com/benchflow-ai/skillsbench . The extracted snapshot matches all
87 per-task content digests pinned in the benchmark's own `registry.json`
(`results/digests_v1.1.txt`). The same analysis is repeated on v1.0 (tag
`v1.0`, commit `14f3396`, 87 of 87 digests match) and on `main` at `c4fd665`
(9 Dec 2026, the latest commit on 23 Dec 2026). Every headline count is
identical across the three (`results/compare_versions.txt`). This is expected: the
verifiers are unchanged after v1.1, and v1.0 differs only in directory layout.

## Scripts

| script | measures |
|---|---|
| `scripts/coverage_analysis.py` | reward type per verifier; assertion classes (path, schema, numeric format, completeness) |
| `scripts/recoverability.py` | whether the output paths a verifier asserts can be derived from `task.md` alone |
| `scripts/mutation_study.py` | whether a contract derived from task text catches synthetic mechanical output mistakes |
| `scripts/robustness.py` | Wilson and task-clustered bootstrap intervals, an independent reward classifier, leave-one-pattern-out, alternative matching rules, leave-one-mutation-type-out |
| `scripts/assertion_classes_v2.py` | assertion classes on executable test code only (comments, docstrings, prints and assert messages removed), per test function, with a seeded precision-check sample |
| `scripts/recoverability_v2.py` | whether `task.md` names each file the verifier checks (verbatim path, file name, or in-sample deriver), with extraction fixes |
| `scripts/verify_numbers.py` | a second computation of every manuscript number, sharing no classification code with the audit |
| `scripts/verify_digests.py` | snapshot content identity against `registry.json` |
| `scripts/adapt_v10.py` | lays v1.0 out in the v1.1 shape |
| `scripts/compare_versions.py` | cross-version identity check |
| `scripts/make_numbers.py` | writes `results/numbers.tex` for the manuscript |
| `vendor/derive_contract.py`, `vendor/check_deliverable.py` | the contract deriver and checker under test (github.com/manunicholasjacob/skill-lift, MIT, commit 009f4ce; developed on these SkillsBench tasks, so in-sample) |

`results/hand_audit_v1.1.md` (the file name is historical) and `results/test_tags_handcheck.md` hold the
precision checks.

## Provenance of judgments

Every judgment in this repository that is not a fixed rule (the precision samples, the reading of
single-hit verifiers, the per-test labels in `results/test_labels_hand.json`, and whether a task states a
requirement in `results/exp_b_trace_stated.json`) was made by a large language model (Claude) reading the
verifier source and task text. The file name `test_labels_hand.json` is historical. The trace-level
analysis (`scripts/exp_b_trace.py`) uses fixed text rules and can be re-run on the trial records. A blind
human labelling sheet for the 31 fail-to-pass pairs, with an agreement script, is kept outside this
repository until it is filled in.

## Experiment B (public trial records)

    python3 -I scripts/exp_b_ctrf.py DATA_DIR results/test_labels_hand.json results/exp_b_hand.json
    python3 -I scripts/exp_b_fired.py DATA_DIR results/exp_b_fired.json
    python3 -I scripts/exp_b_trace.py DATA_DIR results/exp_b_fired.json results/test_labels_hand.json results/exp_b_trace.json
    python3 -I scripts/exp_b_trace_verify.py DATA_DIR

DATA_DIR holds `verifier/ctrf.json`, `verifier/reward.txt`, `result.json` and `config.json` for every trial in
the Hugging Face dataset `benchflow/skillsbench-trajectories-apr2026`, revision 841dfc7 (18 MB). The trial
data are untrusted: run with `-I` and keep scripts outside the data folder.

## Reproduce

    scripts/run_all.sh /path/to/skillsbench-clone

About five minutes on a laptop. The last step prints every manuscript number next to its
second computation and exits non-zero on any mismatch. Benchmark snapshots go to `snapshots/`
(not committed; rebuilt from the pinned tags).
