#!/bin/bash
# HOOK for speed-sweep.py: one fixed question answered greedily, so a broken setup shows at once. Saves the text to compare setups.
curl -s -m 60 http://127.0.0.1:$2/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"mistral5","max_tokens":220,"temperature":0,
 "reasoning_effort":"low","messages":[{"role":"user","content":"In three sentences: why does a CPU cache make loops over an array faster than loops over a linked list?"}]}' |
 python3 -c 'import json,sys; m=json.load(sys.stdin)["choices"][0]["message"]; print((m.get("reasoning_content") or "").strip()+" => "+(m.get("content") or "").strip())' > $3/say-$1.txt 2>&1
head -c 260 $3/say-$1.txt | tr '\n' ' '
