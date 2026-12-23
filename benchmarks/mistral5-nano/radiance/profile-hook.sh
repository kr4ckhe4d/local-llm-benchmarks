#!/bin/bash
# HOOK for speed-sweep.py's stats13: records which experts NemoChonk uses, on the 13 agent-eval tasks that are not in the
# speed test (Qwen4's saved runs, continued by NemoChonk). The engine writes the counts every 30 s.
name=$1 port=$2 o=$3; D=$(cd "$(dirname "$0")" && pwd)
python3 $D/replay-bench.py --host http://127.0.0.1:$port --runs-dir $D/../../agent-eval/results/qwen4-35B-A3B-q6/runs --turns ${TURNS:-4} --rep 1 \
  --skip markdown-uneven-backticks,slow-dedupe,click-func-type-message,click-default-map-nargs,sqlparse-begin-end-split,tomlkit-inline-table-delete,tomlkit-multiline-comment,tomlkit-sort-keys
sleep 32; cp $o/xstats/expert-stats.json $o/xstats/profile-13tasks.json; ls -la $o/xstats/profile-13tasks.json
