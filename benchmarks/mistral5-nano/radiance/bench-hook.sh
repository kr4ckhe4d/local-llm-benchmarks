#!/bin/bash
# HOOK for speed-sweep.py: the standard speed test (radiance-q6/engine-bench.py, greedy): four 512-token replies, then
# cold prompts and 256 tokens far into a session (where the attention cache has taken back the VRAM it lends to the
# experts at shallow depth), then 1, 2 and 4 requests at once.
name=$1 port=$2 o=$3; D=$(cd "$(dirname "$0")" && pwd)
python3 $D/../../radiance-q6/engine-bench.py --host http://127.0.0.1:$port --model ${MODEL:-mistral5} ${KW:+--kwargs "$KW"} --runs 1 --depths ${DEPTHS:-2048,32768,120000,200000} \
  --json $o/bench-$name.json 2>&1 | grep -E '^(==|prefill|depth|conc|Trace|[A-Za-z.]*Error)'
