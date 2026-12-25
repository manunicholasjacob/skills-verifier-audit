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
| `scripts/assertion_classes_v2.py` | assertion classes on executable test code only (comments, docstrings, prints and assert messages removed), per test function, with a seeded hand-check sample |
| `scripts/recoverability_v2.py` | whether `task.md` names each file the verifier checks (verbatim path, file name, or in-sample deriver), with extraction fixes |
| `scripts/verify_numbers.py` | a second computation of every manuscript number, sharing no classification code with the audit |
| `scripts/verify_digests.py` | snapshot content identity against `registry.json` |
| `scripts/adapt_v10.py` | lays v1.0 out in the v1.1 shape |
| `scripts/compare_versions.py` | cross-version identity check |
| `scripts/make_numbers.py` | writes `results/numbers.tex` for the manuscript |
| `vendor/derive_contract.py`, `vendor/check_deliverable.py` | the contract deriver and checker under test (github.com/manunicholasjacob/skill-lift, MIT, commit 009f4ce; developed on these SkillsBench tasks, so in-sample) |

`results/hand_audit_v1.1.md` holds the manual checks.

## Reproduce

    scripts/run_all.sh /path/to/skillsbench-clone

About five minutes on a laptop. The last step prints every manuscript number next to its
second computation and exits non-zero on any mismatch. Benchmark snapshots go to `snapshots/`
(not committed; rebuilt from the pinned tags).
