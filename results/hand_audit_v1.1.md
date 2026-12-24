# Hand audit of the path assertion class (SkillsBench v1.1)

Sample: 10 of the 71 verifiers the regex classifier puts in the `path` class,
drawn with `random.seed(7); random.sample(flagged, 10)` over the task names in
`coverage_analysis_v1.1.json`. For each, the matching lines of
`verifier/test_outputs.py` were read by hand.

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

# Reward type: the six verifiers that are not all-or-nothing

Primary classifier (`coverage_analysis.py`, keyword rules on test.sh) and the
independent classifier (`robustness.py`, every value written to reward.txt,
and whether test_outputs.py writes reward.txt itself) agree on 86 of 86.

| task | how reward.txt is written |
|---|---|
| civ6-adjacency-optimizer | computed score written from Python |
| crystallographic-wyckoff-position-analysis | computed score written from Python |
| debug-trl-grpo | computed score written from Python |
| dialogue-parser | fraction of tests passed |
| drone-planning-control | n_success / n_total written by a test |
| lab-unit-harmonization | fraction of tests passed |

The 87th task, setup-fuzzing-py, has no test_outputs.py (its verifier is
test_lib.py + test_setup.py) and writes a PERCENTAGE to reward.txt, so it is
partial credit as well. Over all 87 tasks: 80 all-or-nothing, 7 not.
