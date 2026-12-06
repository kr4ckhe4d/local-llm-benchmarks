#!/usr/bin/env bash
# One decode token's dispatch sequence (name, duration, gap) after skipping ~100 tokens, R9700 alone, no drafter.
#   setsid nohup benchmarks/qwen4-decode/seq.sh [bin-dir] > benchmarks/qwen4-decode/seq-base.log 2>&1 &
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode
BIN=${1:-$HOME/llama.cpp-q4dec/build/bin}
M=$HOME/llama.cpp/models/Qwen4-35B-A3B/UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf
export HIP_VISIBLE_DEVICES=1
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-bench; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
LD_PRELOAD="/opt/rocm/lib/libamdhip64.so $D/libktrace.so" KTRACE_SKIP=${SKIP:-240000} KTRACE_SEQ=${SEQ:-4900} KTRACE_DIV=160 \
  $BIN/llama-bench -m $M -lm dio -lzm on -ngl 99 -ot per_layer_token_embd=CPU -fa 1 -ctk f16 -ctv f16 ${BENCH_ARGS:--p 0 -n 160 -r 1} --no-warmup -o md 2>&1 \
  | grep -E "^(SEQ|==|\|)|us/step"
