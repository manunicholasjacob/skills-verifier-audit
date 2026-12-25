# Pre-registration: Experiment B, per-test CTRF reanalysis (committed 25 Dec 2026, before any trial data is downloaded or read)

## Question
In public SkillsBench trials, how many failed runs fail only on contract tests (output path, schema,
completeness), and how many no-skill failures that become passes with skills had only contract failures?

## Data
Hugging Face dataset `benchflow/skillsbench-trajectories-apr2026`, revision
`841dfc7d248bb0b1cd35fa65bb993a1eba0d1d2f` (listing read 25 Dec 2026: 925 trials in 4 jobs,
opus47 and sonnet46, with and without skills, trial 1 only; 213 `verifier/ctrf.json`, 251
`verifier/reward.txt`, 61 tasks with a CTRF file). Only `verifier/ctrf.json`, `verifier/reward.txt`,
`result.json` and `config.json` are needed. Untrusted: stored outside this repository, read as JSON or
text only, all Python run with `-I`, nothing in it executed.

## Test tags (frozen now)
`scripts/tag_tests.py` on the v1.1 snapshot, output `results/test_tags_v1.1.json`
(sha256 21e75a0465ac6b943c248b18612f36ad01c73a8d7649ee2599d26e101318d17a). Counts: contract 168, domain 152, mixed 127, other 137 of 584 test functions.
Rule in the script docstring. Before outcomes are read, a stratified hand check of 15 tests per tag
(seed 20261226) is recorded in `results/test_tags_handcheck.md`; tags are not edited after that.

## Matching and exclusions
CTRF test names are matched to tags by test function name (class prefix optional). Trials without a CTRF
file, with unparseable JSON, or with any failing test that does not match a v1.1 test function
(the runs predate the v1.1 release of 14 June 2026) are excluded and counted. `other` tags count as
domain in the primary analysis.

## Outcomes (task-clustered percentile bootstrap, 2000 reps, seed 20261226)
1. Share of failed no-skill trials whose failing tests are all `contract`.
2. The same for with-skill trials.
3. Among (model, task) pairs where the no-skill trial failed and the with-skill trial passed, the share
   whose no-skill failing tests are all `contract` (primary outcome).
Primary: `mixed` counted as domain. Sensitivity: `mixed` counted as contract.

## Verdict rules (fixed now)
For outcome 3, primary analysis: upper 95% bound below 10% = "contract recovery explains few observed
flips"; lower bound above 25% = "contract recovery explains a substantial share of flips"; otherwise
"inconclusive". If fewer than 10 flips are available, the verdict is "too few flips to say".

## Limits stated in advance
Two models, one harness (Claude Code), one trial per arm, April 2026 runs; not the 18 configurations
behind the paper's headline.

## Analysis script
`scripts/exp_b_ctrf.py` (tested on a two-trial synthetic fixture only).

## Amendment 1 (25 Dec 2026, before any trial data is downloaded or read)
The hand check (`results/test_tags_handcheck.md`) found the automatic tags invalid at test level (contract
tag agrees in 5 of 15). Primary analysis therefore uses hand labels: every test function that appears as
failing in at least one trial is labelled contract, domain or mixed from the v1.1 verifier source alone,
with the trial's model, arm and outcome hidden from the labeller (the labelling script shows only task,
test name and source). Labels are saved to `results/test_labels_hand.json` and committed before
`exp_b_ctrf.py` is run on them. The automatic tags are reported as a secondary analysis only. Outcomes,
bootstrap and verdict rules are unchanged.

## Correction (25 Dec 2026)
The precision check of the frozen tags and the Amendment 1 labels were made by a large language model (Claude) reading the
verifier source under the stated blinding, not by a person. A post hoc, rule-based classification of the fired assertions is in
`scripts/exp_b_trace.py`; it is not part of this plan.
