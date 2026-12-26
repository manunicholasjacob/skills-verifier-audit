#!/usr/bin/env bash
# Rebuild every result from a SkillsBench checkout. Standard library Python only.
# Usage: scripts/run_all.sh /path/to/skillsbench-git-clone [/path/to/trial-records]
# Network: only if the clone lacks the v1.0/v1.1 tags or commit c4fd665, in which case
# the script runs `git fetch --tags origin` once.
set -euo pipefail
PY=${PYTHON:-python3}
SB=${1:?path to a git clone of github.com/benchflow-ai/skillsbench}
TRIALS=${2:-}   # optional: folder with the public trial records (Experiment B)
MAIN=c4fd665ad7221c9071263668fd77adf6ad3703d7
HERE=$(cd "$(dirname "$0")/.." && pwd)
cd "$HERE"
mkdir -p snapshots results
if ! git -C "$SB" rev-parse -q --verify v1.1 >/dev/null || ! git -C "$SB" rev-parse -q --verify v1.0 >/dev/null \
   || ! git -C "$SB" cat-file -e "$MAIN^{commit}" 2>/dev/null; then
  git -C "$SB" fetch --tags origin
fi
for spec in v1.1:v1.1 v1.0:v1.0 $MAIN:main-c4fd665; do
  ref=${spec%%:*}; d=${spec##*:}
  rm -rf "snapshots/$d"; mkdir -p "snapshots/$d"
  # autocrlf off: the registry digests are over the committed bytes
  git -C "$SB" -c core.autocrlf=false archive "$ref" tasks | tar -x -C "snapshots/$d"
done
git -C "$SB" -c core.autocrlf=false show $MAIN:registry.json > snapshots/registry_main-c4fd665.json
"$PY" scripts/verify_digests.py snapshots/v1.1 snapshots/registry_main-c4fd665.json 1.1 | tee results/digests_v1.1.txt
"$PY" scripts/verify_digests.py snapshots/v1.0 snapshots/registry_main-c4fd665.json 1.0 | tee results/digests_v1.0.txt
"$PY" scripts/adapt_v10.py snapshots/v1.0 snapshots/v1.0-adapted
for v in v1.1 v1.0-adapted main-c4fd665; do
  for s in coverage_analysis recoverability mutation_study; do
    AUDIT_OUT="results/${s}_$v.json" "$PY" scripts/$s.py "snapshots/$v" > /dev/null
  done
done
"$PY" scripts/robustness.py snapshots/v1.1 results v1.1 > results/robustness_v1.1.txt
"$PY" scripts/assertion_classes_v2.py snapshots/v1.1 results v1.1 > /dev/null
"$PY" scripts/recoverability_v2.py snapshots/v1.1 results v1.1 > /dev/null
"$PY" scripts/make_numbers.py results v1.1 results/numbers.tex
"$PY" scripts/compare_versions.py results | tee results/compare_versions.txt
"$PY" scripts/verify_numbers.py snapshots/v1.1 results v1.1 | tee results/verify_numbers_v1.1.txt
if [ -n "$TRIALS" ]; then
  "$PY" -I scripts/exp_b_ctrf.py "$TRIALS" results/test_labels_hand.json results/exp_b_hand.json > results/exp_b_hand.txt
  "$PY" -I scripts/exp_b_fired.py "$TRIALS" results/exp_b_fired.json
  "$PY" -I scripts/exp_b_trace.py "$TRIALS" results/exp_b_fired.json results/test_labels_hand.json results/exp_b_trace.json > results/exp_b_trace.txt
  "$PY" -I scripts/exp_b_trace_verify.py "$TRIALS" | tee results/exp_b_trace_verify.txt
  "$PY" -I scripts/exp_b_verify.py "$TRIALS" results/test_labels_hand.json | tee results/exp_b_verify.txt
  "$PY" -I scripts/exp_b_missing_name.py results/exp_b_trace.json > results/exp_b_missing_name.json
  "$PY" -I scripts/exp_b_flow.py "$TRIALS" > results/exp_b_flow.json
  "$PY" scripts/make_numbers.py results v1.1 results/numbers.tex
  "$PY" -I scripts/make_flip_table.py results/exp_b_flip_evidence.json results/flip_table.tex
fi
