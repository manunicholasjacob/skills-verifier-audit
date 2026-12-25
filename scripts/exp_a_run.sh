#!/usr/bin/env bash
# Experiment A runner (PREREG_A.md, Amendment 1). NOT YET RUN: needs Manu's approval of the
# image pulls and package installs listed in YOUR_CLICKS_R4.md (item "Experiment A").
#
# Run inside WSL from the repository root:
#   flock /tmp/LAPTOP_BENCH.lock bash scripts/exp_a_run.sh [task ...]
# One task container at a time. Refuses to start between 13:00 and 23:00 UTC unless
# FORCE_IDLE=1 is set after checking the machine is idle.
#
# Per task: build the image from the v1.1 Dockerfile, run oracle/solve.sh, run the
# official verifier, keep the task only if the oracle scores 1, then for each mutation
# restore the oracle output, mutate a host copy with scripts/exp_a_mutate.py, copy it
# back, re-run the verifier and record the reward. Results: results/exp_a/<task>.tsv
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
SNAP=snapshots/v1.1/tasks
OUT=results/exp_a
mkdir -p "$OUT"

hour=$(date -u +%H)
if [ "$hour" -ge 13 ] && [ "$hour" -lt 23 ] && [ "${FORCE_IDLE:-0}" != 1 ]; then
  echo "inside 13:00 to 23:00 UTC; set FORCE_IDLE=1 only if the machine is idle" >&2; exit 2
fi

MUTS="mut_wrong_name mut_missing mut_key_drift mut_wrapper mut_scientific mut_drop_key mut_index_column mut_rename_column mut_empty_cells"
TASKS=${*:-$("$PY" -I -c "import json;print(' '.join(sorted({t['task'] for t in json.load(open('results/robustness_v1.1.json'))['mutation_trials']})))")}

reward() {  # run the official verifier in container $1, print reward
  docker exec "$1" bash -c 'rm -f /logs/verifier/reward.txt; mkdir -p /logs/verifier; bash /verifier/test.sh >/dev/null 2>&1; cat /logs/verifier/reward.txt 2>/dev/null || echo NA'
}

for t in $TASKS; do
  [ -f "$OUT/$t.tsv" ] && { echo "skip $t (done)"; continue; }
  img="skva-$t"; c="skva-run-$t"
  docker build -q -t "$img" "$SNAP/$t/environment" >/dev/null
  docker rm -f "$c" >/dev/null 2>&1 || true
  docker run -d --name "$c" -w /root "$img" sleep infinity >/dev/null
  docker cp "$SNAP/$t/oracle" "$c:/oracle"
  docker cp "$SNAP/$t/verifier" "$c:/verifier"
  set +e; docker exec "$c" bash /oracle/solve.sh >/dev/null 2>&1; oracle_rc=$?; set -e
  base=$(reward "$c"); base2=$(reward "$c")   # verifier run twice on the unmodified oracle output
  [ "$base" = "$base2" ] || base="UNSTABLE($base,$base2)"
  out=$("$PY" -I -c "
import sys; sys.path.insert(0,'vendor'); from derive_contract import derive
a=[x for x in derive(open('$SNAP/$t/task.md',encoding='utf-8').read())['artifacts'] if not x['path'].startswith('<') and x.get('format') in ('json','csv','tsv')]
print(a[0]['path'] if a else '')")
  tmp=$(mktemp -d)
  printf "task\tmutation\tresult_file\treward\n" > "$tmp/res.tsv"
  printf "%s\tORACLE(rc=%s)\t%s\t%s\n" "$t" "$oracle_rc" "$out" "$base" >> "$tmp/res.tsv"
  if [ "$base" = "1" ] && [ -n "$out" ] && docker cp "$c:$out" "$tmp/orig" 2>/dev/null; then
    d=$(dirname "$out")
    for m in $MUTS; do
      rm -rf "$tmp/w"; mkdir "$tmp/w"; cp "$tmp/orig" "$tmp/w/$(basename "$out")"
      res=$("$PY" -I scripts/exp_a_mutate.py "$SNAP/$t" "$tmp/w/$(basename "$out")" "$m")
      [ "$res" = SKIP ] && continue
      docker exec "$c" rm -f "$out"
      if [ "$res" != MISSING ]; then docker cp "$tmp/w/$res" "$c:$d/$res"; fi
      r=$(reward "$c")
      printf "%s\t%s\t%s\t%s\n" "$t" "$m" "$res" "$r" >> "$tmp/res.tsv"
      [ "$res" != MISSING ] && [ "$res" != "$(basename "$out")" ] && docker exec "$c" rm -f "$d/$res"
      docker cp "$tmp/orig" "$c:$out"
    done
  fi
  mv "$tmp/res.tsv" "$OUT/$t.tsv"; rm -rf "$tmp"
  docker rm -f "$c" >/dev/null
  echo "done $t (oracle reward $base)"
done
