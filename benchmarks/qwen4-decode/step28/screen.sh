#!/usr/bin/env bash
# Step 28 screen: llama-bench pp2/pp3/pp4 (+ tg64 as a control) for each block-shape build, two alternating rounds,
# then a kernel trace of a 3-token pass per build. Huihui Qwen3.8 UD-Q6_K_XL, q8_0 KV, R9700 alone.
#   setsid nohup benchmarks/qwen4-decode/step28/screen.sh w4r2 w4r1 ... > benchmarks/qwen4-decode/step28/screen.log 2>&1 &
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode; OUT=$D/step28; V=/mnt/fast/q4dec-var
M=/mnt/fast/models/Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf
COMMON="-m $M -lm dio -lzm on -ngl 99 -fa 1 -ctk q8_0 -ctv q8_0"
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-bench; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for round in 1 2; do
  for v in "$@"; do
    echo "== $v round $round"
    HIP_VISIBLE_DEVICES=1 LD_LIBRARY_PATH=$V/$v $V/$v/llama-bench $COMMON -p 2,3,4 -n 64 -r 10 -o md 2>&1 \
      | grep -E "pp[0-9]|tg64" | sed -E 's/\|.*(pp[0-9]+|tg64) *\|/ \1/'
  done
done
for v in "$@"; do
  HIP_VISIBLE_DEVICES=1 LD_LIBRARY_PATH=$V/$v LD_PRELOAD="/opt/rocm/lib/libamdhip64.so $D/libktrace.so" \
    KTRACE_SKIP=0 KTRACE_DIV=100 $V/$v/llama-bench $COMMON -p 3 -n 0 -r 100 --no-warmup -o md > $OUT/trace-pp3-$v.log 2>&1
  echo "== trace $v: $(grep 'ktrace:' $OUT/trace-pp3-$v.log)"
done
