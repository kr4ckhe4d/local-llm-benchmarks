#!/bin/bash
# HOOK for glimmer-sweep.py's prof arms (profile-ops puts a barrier around every operation, so only the shares mean anything): one short
# prompt and a 300-token reply. ../mistral5-nano/radiance/prof-table.py subtracts two of the tables the engine prints every 32 steps.
name=$1 port=$2 o=$3
curl -s -m 280 http://127.0.0.1:$port/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"glimmer","max_tokens":700,"seed":7,
 "reasoning_effort":"high","messages":[{"role":"user","content":"Write a Python function that merges overlapping date ranges, with tests."}]}' |
 python3 -c 'import json,sys; u=json.load(sys.stdin)["usage"]; print("profiled reply:", u["prompt_tokens"], "in,", u["completion_tokens"], "out")'
docker logs radiance-glimmer-sweep > $o/$name-table.log 2>&1; python3 "$(dirname "$0")/../mistral5-nano/radiance/prof-table.py" $o/$name-table.log 34
