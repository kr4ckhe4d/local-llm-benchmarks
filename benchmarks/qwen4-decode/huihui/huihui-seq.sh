#!/usr/bin/env bash
# One huihui decode token's dispatch sequence (fusions on), R9700 alone.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode
BIN=$HOME/llama.cpp/build/bin
M=/mnt/fast/models/Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf
export HIP_VISIBLE_DEVICES=1
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-bench; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for B in "-p 0 -n 128 -r 1" "-p 3 -n 0 -r 100"; do
  echo "== $B"
  LD_PRELOAD="/opt/rocm/lib/libamdhip64.so $D/libktrace.so" KTRACE_SKIP=100000 KTRACE_SEQ=1300 \
    $BIN/llama-bench -m $M -lm dio -lzm on -ngl 99 -fa 1 -ctk q8_0 -ctv q8_0 $B --no-warmup -o md 2>&1 | grep -E '^SEQ'
done
