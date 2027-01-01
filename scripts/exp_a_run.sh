#!/usr/bin/env bash
# Experiment A runner (PREREG_A.md, Amendments 1 and 2). It pulls container images and installs packages.
#
# Runs on a GitHub-hosted Linux runner, one job per task (Amendment 2), from the
# repository root:  bash scripts/exp_a_run.sh TASK
# ORACLE_ONLY=1 stops after the two verifier runs on unmodified oracle output.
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

TASKS=${*:-$("$PY" -I -c "import json;print(' '.join(sorted({t['task'] for t in json.load(open('results/robustness_v1.1.json'))['mutation_trials']})))")}

reward() {  # run the official verifier in container $1, print reward
  docker exec "$1" bash -c 'rm -f /logs/verifier/reward.txt; mkdir -p /logs/verifier; timeout 1800 bash /verifier/test.sh >/logs/last_test.txt 2>&1; (cat /logs/verifier/reward.txt 2>/dev/null || echo NA) | head -1 | sed "s/[[:space:]]//g; s/^1\.0*$/1/"'
}

for t in $TASKS; do
  [ -f "$OUT/$t.tsv" ] && { echo "skip $t (done)"; continue; }
  img="skva-$t"; c="skva-run-$t"
  docker build -q -t "$img" "$SNAP/$t/environment" >/dev/null || { printf "%s\tBUILD_FAILED\t\tNA\n" "$t" > "$OUT/$t.tsv"; continue; }
  docker rm -f "$c" >/dev/null 2>&1 || true
  docker run -d --name "$c" "$img" sleep infinity >/dev/null
  docker cp "$SNAP/$t/oracle" "$c:/oracle"
  docker cp "$SNAP/$t/verifier" "$c:/verifier"
  # candidate deliverables, in the order task.md names them; files present before the oracle runs are inputs
  cands=$("$PY" -I -c "
import sys; sys.path.insert(0,'vendor'); from derive_contract import derive
for x in derive(open('$SNAP/$t/task.md',encoding='utf-8').read())['artifacts']:
    if not x['path'].startswith('<') and x.get('format') in ('json','csv','tsv'): print(x['path'])")
  # checksum and path of every JSON, CSV or TSV file before and after the oracle
  sums() { docker exec "$c" bash -c "find / -xdev \\( -name '*.json' -o -name '*.csv' -o -name '*.tsv' \\) -type f -not -path '/proc/*' -not -path '/oracle/*' -not -path '/verifier/*' -print0 2>/dev/null | xargs -0 -r sha256sum 2>/dev/null" || true; }
  sums > "$OUT/$t.pre.txt"; echo none >> "$OUT/$t.pre.txt"
  wd=$(docker inspect -f '{{.Config.WorkingDir}}' "$img"); wd=${wd:-/root}
  set +e; docker exec "$c" timeout 3600 bash /oracle/solve.sh >"$OUT/$t.solve.log" 2>&1; oracle_rc=$?; set -e
  changed=$(sums | grep -vxF -f "$OUT/$t.pre.txt" || true); rm -f "$OUT/$t.pre.txt"  # new or altered by the oracle
  base=$(reward "$c"); docker cp "$c:/logs/last_test.txt" "$OUT/$t.verify.log" >/dev/null 2>&1 || true; base2=$(reward "$c")   # verifier run twice on the unmodified oracle output
  [ "$base" = "$base2" ] || base="UNSTABLE($base,$base2)"
  out=""
  for p in $cands; do
    case "$p" in /*) q="$p";; *) q="${wd%/}/${p#./}";; esac
    if sed 's/^[0-9a-f]\{64\}  //' <<<"$changed" | grep -qxF -- "$q"; then out="$q"; break; fi
    hit=$(sed 's/^[0-9a-f]\{64\}  //' <<<"$changed" | awk -v b="/$(basename "$p")" 'substr($0,length($0)-length(b)+1)==b' || true)
    if [ -n "$hit" ] && [ "$(wc -l <<<"$hit")" = 1 ]; then out="$hit"; break; fi
  done
  tmp=$(mktemp -d)
  printf "task\tmutation\tresult_file\treward\n" > "$tmp/res.tsv"
  printf "%s\tORACLE(rc=%s)\t%s\t%s\n" "$t" "$oracle_rc" "$out" "$base" >> "$tmp/res.tsv"
  if [ "${ORACLE_ONLY:-0}" != 1 ] && [ "$base" = "1" ] && [ -n "$out" ] && docker cp "$c:$out" "$tmp/orig" 2>/dev/null; then
    d=$(dirname "$out")
    for m in $("$PY" -I scripts/exp_a_mutate.py --list "$out"); do
      rm -rf "$tmp/w"; mkdir "$tmp/w"; cp "$tmp/orig" "$tmp/w/$(basename "$out")"
      res=$("$PY" -I scripts/exp_a_mutate.py "$SNAP/$t" "$tmp/w/$(basename "$out")" "$m")
      [ "$res" = SKIP ] && continue
      docker exec "$c" rm -f "$out"
      if [ "$res" != MISSING ]; then docker cp "$tmp/w/$res" "$c:$d/$res"; fi
      r=$(reward "$c"); docker cp "$c:/logs/last_test.txt" "$OUT/$t.$m.log" >/dev/null 2>&1 || true
      printf "%s\t%s\t%s\t%s\n" "$t" "$m" "$res" "$r" >> "$tmp/res.tsv"
      [ "$res" != MISSING ] && [ "$res" != "$(basename "$out")" ] && docker exec "$c" rm -f "$d/$res"
      docker cp "$tmp/orig" "$c:$out"
    done
  fi
  mv "$tmp/res.tsv" "$OUT/$t.tsv"; rm -rf "$tmp"
  docker rm -f "$c" >/dev/null
  echo "done $t (oracle reward $base)"
done
