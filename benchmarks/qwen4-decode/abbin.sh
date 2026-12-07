#!/usr/bin/env bash
# llama-bench A/B of two builds (pp3 = a 3-token verify-sized pass, tg256), alternating, R9700 alone, no drafter.
# MODEL=<gguf> replaces the Q6 file, GPUS=0,1 uses both cards (a Q8_0 needs them).
set -u
REPO=$HOME/code/local-llm-benchmarks
A=${A:?bin dir A}; B=${B:?bin dir B}
M=${MODEL:-$HOME/llama.cpp/models/Qwen4-35B-A3B/UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf}
export HIP_VISIBLE_DEVICES=${GPUS:-1}
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-bench; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for arm in A:$A B:$B A:$A B:$B; do
  echo "== ${arm%%:*}"
  LD_LIBRARY_PATH=${arm#*:} ${arm#*:}/llama-bench -m $M -lm dio -lzm on -ngl 99 -ot per_layer_token_embd=CPU -fa 1 -ctk f16 -ctv f16 -p 3 -n 256 -r 30 -o md 2>&1 | grep -E "pp3|tg256" | sed -E 's/\|.*(pp3|tg256) *\|/ \1/'
done
