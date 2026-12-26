# Precision check of the path assertion class (SkillsBench v1.1)

Sample: 10 of the 71 verifiers the regex classifier puts in the `path` class,
drawn with `random.seed(7); random.sample(flagged, 10)` over the task names in
`coverage_analysis_v1.1.json`. For each, the matching lines of
`verifier/test_outputs.py` were read by a large language model (Claude).

| task | asserts that a deliverable exists at a fixed path? |
|---|---|
| manufacturing-codebook-normalization | yes (`_exists(PRED_JSON)`, "Missing required output") |
| enterprise-information-search | yes (`os.path.exists(ANSWER_PATH)`) |
| pddl-tpp-planning | yes (`os.path.exists(out)`, "Missing output file") |
| civ6-adjacency-optimizer | yes (`paths["solution"].exists()`) |
| debug-trl-grpo | no: checks that library source files were not deleted (an integrity check, not a deliverable) |
| dynamic-object-aware-egomotion | yes (`/root/pred_instructions.json`, `/root/pred_dyn_masks.npz`) |
| multilingual-video-dubbing | yes (`OUTPUT_VIDEO`, "Final video missing") |
| court-form-filling | yes (`OUTPUT_FILE.exists()`) |
| shock-analysis-supply | yes (`TEST_FILE.exists()` on the agent's workbook) |
| grid-dispatch-operator | yes (`os.path.exists(OUTPUT_FILE)`) |

Result: 9 of 10 are true output-path assertions; 1 false positive.

# Reward type: the seven verifiers that are not all-or-nothing

Primary classifier (`coverage_analysis.py`, keyword rules on test.sh) and the
independent classifier (`robustness.py`, every value written to reward.txt,
and whether any Python file in the verifier writes reward.txt) agree on 86 of 86.

| task | how reward.txt is written |
|---|---|
| civ6-adjacency-optimizer | computed score written from Python |
| crystallographic-wyckoff-position-analysis | computed score written from Python |
| debug-trl-grpo | computed score written from Python |
| dialogue-parser | fraction of tests passed |
| drone-planning-control | n_success / n_total written by a test |
| lab-unit-harmonization | fraction of tests passed |
| tictoc-unnecessary-abort-detection | graded policy-ladder score from score_outputs.py, called by test.sh after pytest passes |

The 87th task, setup-fuzzing-py, has no test_outputs.py (its verifier is
test_lib.py + test_setup.py) and writes a PERCENTAGE to reward.txt, so it is
partial credit as well. Over all 87 tasks: 79 all-or-nothing, 8 not (corrected 25 Dec 2026; the first
version of this note missed the tictoc helper script).

# Round 1 (25 Dec 2026)

## Reward type correction

tictoc-unnecessary-abort-detection: test.sh runs `python3 /verifier/score_outputs.py` after
pytest passes; `policy_ladder_reward()` there writes graded values. Both classifiers now read
every Python file in the verifier directory. Result: 79 of 86 pytest verifiers all-or-nothing;
8 of 87 tasks non-binary. civ6-adjacency-optimizer's evaluate.py also writes reward and was
already classified as a continuous score.

## Class precision on executable test code (classes_v2_v1.1.json, seed 20261225)

Judged by a large language model (Claude). For each class, 8 verifiers drawn at random; the first matching line
of the cleaned code and its test function were read, and each hit judged a check of an
output's form (yes) or not (no).

| class | yes/8 | the "no" cases |
|---|---|---|
| path | 8 | none (with the earlier 9/10: 17/18) |
| schema | 6 | python-scala-translation (internal results dict), syzkaller-ppdev-syzlang (content of generated code) |
| completeness | 5 | glm-lake-mendota, hvac-control (empty-data guards), dynamic-object-aware-egomotion (internal parse) |
| numeric format | 1 | debug-trl-grpo, glm-lake-mendota, drone-planning-control, manufacturing-codebook-normalization (internal rounding); pptx-reference-formatting, shock-analysis-demand, mars-clouds-clustering (tolerance constants) |

Numeric format is excluded from all aggregates.

## File names in task text (recoverability_v2_v1.1.json)

Every file-name-only match (12 files in 7 tasks) was read in context in task.md by the same model; all 12 name
the deliverable, with the directory given separately or by the default working directory.
Excluded as verifier-written: adaptive-cruise-control /root/tuning_backup.yaml and
/root/results_backup.csv (test_outputs.py l.329 to 330), flink-query /app/workspace/out.txt
(test_outputs.py l.39). Kept as deliverables: powerlifting-coef-calc /root/data/openipf.xlsx and
dapt-intrusion-detection /root/network_stats.csv (Dockerfile-copied templates the task tells the
agent to fill in place). The one unnamed file: flink-query's jar, whose name is fixed by pom.xml.
