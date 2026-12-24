#!/bin/bash
# HOOK for ../agent-eval/run-radiance-preset.sh (LABEL PORT OUTDIR, MODEL in the environment): how close this setup is to the uncensored model's own BF16 answers
# (chat-ref-bf16.json, made by ref.sh; both cards, as served), and which of 24 mild questions it turns down (refusals.py). REPS set: the saved coding turns first, that many passes
name=$1 port=$2 o=$3; D=$(cd "$(dirname "$0")" && pwd)
[ -z "${REPS:-}" ] || SETS=nemo TURNS=6 MAXTOK=800 "$D/../qwen4-speed/replay-hook.sh" "$name" "$port" "$o"
REF=$D/chat-ref-bf16.json CHECKS=kld "$D/../qwen4-speed/check-hooks.sh" "$name" "$port" "$o"
python3 "$D/refusals.py" "http://127.0.0.1:$port" "$MODEL" "$o/refusals-$name.json" > "$o/refusals-$name.txt" 2>&1; head -1 "$o/refusals-$name.txt"
