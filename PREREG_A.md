# Pre-registration: Experiment A, oracle mutation through the official verifiers (committed 25 Dec 2026, before any run)

## Question
When a correct output (the task's own oracle solution) carries one form-only slip, how often does the
official SkillsBench v1.1 verifier score it zero, and does that depend on whether the violated requirement
is stated in task.md?

## Tasks and mutations
The 37 tasks whose derived contract names a JSON, CSV or TSV deliverable (mutation_study.py). For each:
build the task image from its v1.1 Dockerfile, run \`oracle/solve.sh\`, run the official \`test.sh\`, and keep
the task only if the oracle scores 1. Then, one at a time on a fresh copy of the oracle's real output:
neighbouring file name, file missing, camelCase keys, list wrapped in an object, scientific notation,
dropped field, stray index column, renamed column, empty cell (same definitions as Section 3; a mutation
that does not apply to the file is skipped). Re-run \`test.sh\`, record the reward.

## Outcomes
Share of applied mutations that move the reward from 1 to below 1, by mutation and overall, task-clustered
bootstrap (2000 reps, seed 20261227); split by whether task.md states the violated requirement (file name
for file-level; the field name for field-level; format rules as stated or not), labelled by hand before
any run and recorded in \`results/exp_a_stated_labels.json\`.

## Verdict rules (fixed now)
Overall flip share: lower 95% bound above 50% = "the verifiers are strict on form"; upper bound below 20% =
"the verifiers are lenient on form"; otherwise "mixed". Stated vs unstated: a difference whose 95% interval
excludes zero is reported as a difference; otherwise "no detectable difference".

## Operating rules
WSL Docker only, \`flock /tmp/LAPTOP_BENCH.lock\`, one task container at a time, outside 13:00 to 23:00 UTC
unless the machine is idle; image pulls and package installs are the task's own. Runner script
\`scripts/exp_a_run.sh\` is committed before the first run.

## Amendment 1 (25 Dec 2026, before any run)
Primary outcome: only the six form-only mutations (neighbouring file name, camelCase keys, list wrapped in an object, scientific
notation, stray index column, renamed column). The missing file, dropped field and empty cell lose content and are reported
separately. The runner logs oracle exit codes, runs the official verifier twice on the unmodified oracle output, and keeps a task
only if both runs score 1. The "stated" labels will be made before any run and the method of labelling recorded with them.

## Amendment 2 (1 Jan 2027, before any run)
1. Runs move from the laptop to GitHub-hosted Linux runners, one job per task, so the laptop lock and hours no longer
   apply. Ten containers or fewer run at once. Each verifier call is limited to 30 minutes.
2. A content control is added: `mut_values` multiplies every number in the file by 1.1 (integers are rounded and moved by
   at least 1). It is reported next to the form-only mutations and is not part of the primary outcome.
3. The "stated" labels are made by a language model from `task.md` alone, before any run, and recorded as such.
4. Runs on unmodified oracle output may be used to debug the runner. No mutated run is looked at before the runner is
   final.
