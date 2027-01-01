# Pre-registration: Experiment C, the frozen trace rules on seven further models (committed 1 Jan 2027, before any trial report is downloaded or read)

## Question
Skills raise the SkillsBench pass rate. How much of the rise comes from fewer form failures, and how much from fewer
content failures, in runs that played no part in writing the trace rules?

## Data
Hugging Face dataset `benchflow/skillsbench-leaderboard`, commit `f104580363a9642563593c475620196ecd36687d`. The 14
directories under `submissions/skillsbench/v1.1/` whose names end in `-src-paper-v1`: Claude Code with Haiku 4.5, Sonnet
4.5, Opus 4.5 and Opus 4.6, Codex with GPT-5.2-Codex, and Gemini CLI with Gemini 3 Flash and Gemini 3 Pro, each with and
without skills. Listing read 1 Jan 2027: 2647 `verifier/ctrf.json` files. None of these models is in Experiment B. Other
directories in the dataset hold no per-test reports.

Read before this plan was written: the file listing, the dataset README, the README and coverage summary of three other
models (which give their pass rates), one `metadata.yaml`, and the README of the paper-v1 archive. No report, reward file
or trace in the 14 directories had been opened. The published aggregate pass rates of these models were known.

The archive states that the original runs did not record a SkillsBench commit. The task version is therefore unknown and
older than v1.1. Files are treated as untrusted data, kept outside this repository and read as JSON or text.

## Rules (frozen)
`kind()` and `bug()` in `scripts/exp_b_trace.py`, and the patterns in `scripts/exp_b_missing_name.py`, at the commit that
adds this file. They were fitted to the 31 pairs of Experiment B and are not changed for this experiment. Any later
version of the rules is reported separately as post hoc.

## Trial classes
A trial is usable if its CTRF report parses and lists at least one test. It is a pass if no test failed. A failed trial
is, in this order, bug (any failing test matches a documented fault), content (any failing test is content), nan, or
form (every failing test is form). Unusable trials are excluded from the primary analysis. In a sensitivity analysis, a
trial with a reward file of 0 and no usable report counts as a failure of class `no_report`.

## Estimates
The unit is a (model, task) cell with at least one usable trial in both arms; cells weigh equally. For each class k, the
drop is the mean over cells of (share of no-skill trials in k) minus (share of with-skill trials in k). The lift is the
mean difference in pass share. The drops sum to the lift exactly.

Primary: S = (drop of form + drop of nan) / lift, with a task-clustered percentile bootstrap (10000 resamples, seed
20270101). The drops are also given in percentage points with the same intervals.

Verdict on S: upper bound below 10%, "fewer form failures explain little of the lift"; lower bound above 25%, "a
substantial share"; otherwise "between". If the 95% interval of the lift includes zero, no verdict.

## Secondary
1. The same decomposition for trials in which every failing test fired on a missing path, key or column name.
2. Lift and form drop for each model.
3. Share of form or nan among failed trials, by arm.
4. Lift-weighted share of form or nan among no-skill failures in cells with positive lift.

## Accuracy of the rules on new data
120 distinct (task, test, statement) failures, 60 that the rules call form or nan and 60 they call content, at most
three per task, drawn with seed 20270102. Two language-model readers label each one separately from the failing
statement, the error and the test source, without the rule's label, model or arm. Disagreements go to a third. We report
agreement, and S recomputed with the error rates this gives. The labels are recorded as model judgments.

## Limits stated in advance
Pytest stops at the first failed assertion in a test function, so a form failure can hide a content failure, and the
drop in form failures is closer to an upper bound. A skill can also turn a form failure into a content failure; the
decomposition is net.

## Notes added before any report was read (1 Jan 2027)
The test source shown to the readers is the pytest trace, which prints the test function up to the failing line, because
the task version of these runs is unknown. The sample is drawn by `scripts/exp_c_sample.py`. Every number in the primary
analysis is computed a second time by a separately written program, and any difference is explained.
