#!/bin/bash
# HOOK for ../agent-eval/run-radiance-preset.sh and qwen4-sweep.py (NAME PORT OUTDIR, MODEL in the environment): the replay of qwen4-sweep.py against a preset as the
# router serves it; REPS, TURNS and MAXTOK as there, SETS is any of nemo own deep
name=$1 port=$2 o=$3; D=$(cd "$(dirname "$0")" && pwd); R=$D/../agent-eval/results
for s in ${SETS:-nemo}; do case $s in nemo) set -- ;; own) set -- --runs-dir $R/qwen4-35B-A3B-iq6r-think/runs ;; deep) set -- --runs-dir $R/cascade3-30B-A3B-iq6r-think/runs --start 0.9 ;; esac
  for r in ${REPS:-1 2 3}; do python3 $D/../mistral5-nano/radiance/replay-bench.py --host http://127.0.0.1:$port --model ${MODEL:-qwen4} --rep $r --effort high --turns ${TURNS:-6} --max-tokens ${MAXTOK:-800} \
    --json "$o/replay-$name-$s-$r.json" "$@"; done; done
