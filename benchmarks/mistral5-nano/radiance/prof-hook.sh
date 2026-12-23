#!/bin/bash
# HOOK for speed-sweep.py's prof arms (profile-ops: a barrier around every operation, so only the shares mean anything):
# one short prompt and a 300-token reply, so nearly every step is a writing step. The engine prints its running table into
# the container log every 32 steps; prof-table.py takes the difference between two of them.
name=$1 port=$2 o=$3
curl -s -m 280 http://127.0.0.1:$port/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"mistral5","max_tokens":300,"seed":7,
 "reasoning_effort":"high","messages":[{"role":"user","content":"Write a Python function that merges overlapping date ranges, with tests."}]}' |
 python3 -c 'import json,sys; u=json.load(sys.stdin)["usage"]; print("profiled reply:", u["prompt_tokens"], "in,", u["completion_tokens"], "out")'
docker logs radiance-m5-sweep > $o/$name-table.log 2>&1; grep -c "per-op timing, rank" $o/$name-table.log
