#!/usr/bin/env bash
# NAME PORT OUTDIR: agent-eval's 8 hardest tasks x3 at effort LEVEL (default high, Mistral 5's own default). The router preset gives
# "low" to a request that names no effort, so effort-probe.py first checks that LEVEL gets through. REPEATS=N runs fewer of each.
set -u
D=$(dirname "$(readlink -f "$0")")
python3 "$D/effort-probe.py" "http://127.0.0.1:$2" "$MODEL" "${LEVEL:=high}" > "$3/effort-probe.txt" 2>&1; rc=$?
cat "$3/effort-probe.txt"; (( rc == 0 )) || { echo "effort $LEVEL does not act: not running"; exit 1; }
EFFORT=$LEVEL exec "$D/../deepseek-v41-1214/hook-think.sh" "$@"
