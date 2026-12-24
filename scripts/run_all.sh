#!/usr/bin/env bash
# Rebuild every result from a SkillsBench checkout. Standard library Python only.
# Usage: scripts/run_all.sh /path/to/skillsbench-git-clone
set -euo pipefail
SB=${1:?path to a git clone of github.com/benchflow-ai/skillsbench}
HERE=$(cd "$(dirname "$0")/.." && pwd)
cd "$HERE"
mkdir -p snapshots results
git -C "$SB" fetch --tags origin
for spec in v1.1:v1.1 v1.0:v1.0 c4fd665ad7221c9071263668fd77adf6ad3703d7:main-c4fd665; do
  ref=${spec%%:*}; d=${spec##*:}
  rm -rf "snapshots/$d"; mkdir -p "snapshots/$d"
  # autocrlf off: the registry digests are over the committed bytes
  git -C "$SB" -c core.autocrlf=false archive "$ref" tasks | tar -x -C "snapshots/$d"
done
git -C "$SB" -c core.autocrlf=false show c4fd665ad7221c9071263668fd77adf6ad3703d7:registry.json > snapshots/registry_main-c4fd665.json
python3 scripts/verify_digests.py snapshots/v1.1 snapshots/registry_main-c4fd665.json 1.1 | tee results/digests_v1.1.txt
python3 scripts/verify_digests.py snapshots/v1.0 snapshots/registry_main-c4fd665.json 1.0 | tee results/digests_v1.0.txt
python3 scripts/adapt_v10.py snapshots/v1.0 snapshots/v1.0-adapted
for v in v1.1 v1.0-adapted main-c4fd665; do
  for s in coverage_analysis recoverability mutation_study; do
    AUDIT_OUT="results/${s}_$v.json" python3 scripts/$s.py "snapshots/$v" > "results/${s}_$v.txt"
  done
done
python3 scripts/robustness.py snapshots/v1.1 results v1.1 > results/robustness_v1.1.txt
python3 scripts/make_numbers.py results v1.1 results/numbers.tex
python3 scripts/compare_versions.py results
