#!/bin/bash
# HOOK (LABEL PORT OUTDIR, MODEL in the environment): Cascade 3's four longest coding sessions (83K to 119K tokens), eight replies of up to 400 tokens each; FIRST=1: one pass of measure.sh's coding turns before it
name=$1 port=$2 o=$3; D=$(cd "$(dirname "$0")" && pwd); B=$D/..
[ "${FIRST:-}" ] && REPS=1 SHORT=1 CHECKS=none "$D/measure.sh" "$name" "$port" "$o"
python3 $B/mistral5-nano/radiance/replay-bench.py --host http://127.0.0.1:$port --model $MODEL --rep 1 --effort high --turns 8 --max-tokens 400 --runs-dir $B/agent-eval/results/cascade3-30B-A3B-iq6r-think/runs \
  --start 0.85 --skip click-default-map-nargs,click-func-type-message,markdown-uneven-backticks,tomlkit-multiline-comment --json "$o/replay-$name-long-1.json"
