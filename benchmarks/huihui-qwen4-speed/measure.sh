#!/bin/bash
# HOOK for ../agent-eval/run-radiance-preset.sh (LABEL PORT OUTDIR, MODEL in the environment): the tests of ../qwen4-speed on the uncensored Qwen4, on one server.
#   coding turns: NemoChonk's saved sessions, six replies of up to 800 tokens from each, REPS passes; then Qwen4's own and Cascade 3's long ones, three replies of up to 400
#   then whatever CHECKS lists (../qwen4-speed/check-hooks.sh); CHECKS=none for nothing more
name=$1 port=$2 o=$3; Q=$(cd "$(dirname "$0")/../qwen4-speed" && pwd)
SETS=nemo REPS="${REPS:-1 2 3}" TURNS=6 MAXTOK=800 "$Q/replay-hook.sh" "$name" "$port" "$o"
[ "${SHORT:-}" ] || SETS="own deep" REPS=1 TURNS=3 MAXTOK=400 "$Q/replay-hook.sh" "$name" "$port" "$o"
curl -s "http://127.0.0.1:$port/stats" > "$o/stats-$name.json"
[ "${CHECKS:-bench}" = none ] || CHECKS="${CHECKS:-bench}" "$Q/check-hooks.sh" "$name" "$port" "$o"
