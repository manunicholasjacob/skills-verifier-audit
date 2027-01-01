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

## Amendment 3 (1 Jan 2027, before any mutated run)
The deliverable is the first JSON, CSV or TSV file that `task.md` names and that does not exist before the oracle runs.
The first version took the first file named, which in two tasks (bike-rebalance, energy-unit-commitment) is an input. A
name without a folder is resolved against the image's working directory, then by a search for the one new file with that
name. A reward written as `1.0` counts as 1. The labels in `results/exp_a_stated_labels.json` use the same files.

## Amendment 4 (1 Jan 2027, before any mutated run)
Each mutation is applied only to the file type it fits; the first runner would have applied table edits to JSON files.
Form-only mutations, which make up the primary outcome:
- JSON: neighbouring file name; camelCase top-level keys; the whole value inside `{"results": ...}`; numbers written as
  strings with the same digits.
- CSV and TSV: neighbouring file name; stray index column; renamed last column; every non-integer number in scientific
  notation with its value kept. The earlier scientific-notation edit replaced a value with 1.5e3, so it changed content.

Reported separately: the same file parsed and written again with nothing changed (control for the rewriting itself),
missing file, dropped field, empty cell, every number times 1.1. A task whose unchanged rewrite does not score 1 is
left out of the primary outcome and named. The verdict rules are unchanged.

Scoring is fixed in `scripts/exp_a_score.py`, committed before any mutated run. "Stated" and "not stated" are compared
directly; "partly" is listed but left out of the difference. A run in which the verifier writes no reward counts as
below 1 and is counted separately.

## Amendment 5 (1 Jan 2027, before any mutated run)
The deliverable is the first JSON, CSV or TSV file named in `task.md` that the oracle creates or changes. Amendment 3
missed tasks in which the oracle fills in a template shipped with the task. Found in the runs on unmodified output.

## State before the first mutated run (1 Jan 2027)
Runs on unmodified output: three tasks cannot be used (earthquake-phase-association and seismic-phase-picking do not
build because a pretrained model can no longer be fetched; the oracle of gravitational-wave-detection stops on a library
import). drone-planning-control writes several files with the same name and is left out by the rule in Amendment 5. The
runner at the commit that adds this note is the one used for the mutated runs.
