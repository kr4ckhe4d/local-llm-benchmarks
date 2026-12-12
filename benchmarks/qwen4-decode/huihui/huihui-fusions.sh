#!/usr/bin/env bash
# Which RDNA4 decode fusions fire on huihui Qwen3.8-27B (qwen35, dense GDN hybrid), and what they buy.
# R9700 alone, router build (has every qwen4-decode commit), on = default, off = GGML_CUDA_RDNA4_OFF=all.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode
BIN=$HOME/llama.cpp/build/bin
M=/mnt/fast/models/Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf
OUT=${OUT:-$D/huihui}
export HIP_VISIBLE_DEVICES=1
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-bench; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
git -C $HOME/llama.cpp log -1 --format='llama.cpp %h %s' | cut -c1-90
COMMON="-m $M -lm dio -lzm on -ngl 99 -fa 1 -ctk q8_0 -ctv q8_0"
# 1) kernel traces: 128 decode tokens, and 100 3-token passes (the MTP verify shape)
for arm in on off; do
  [[ $arm == off ]] && E="GGML_CUDA_RDNA4_OFF=all" || E="GGML_CUDA_RDNA4_OFF="
  env $E LD_PRELOAD="/opt/rocm/lib/libamdhip64.so $D/libktrace.so" KTRACE_SKIP=0 KTRACE_DIV=128 \
    $BIN/llama-bench $COMMON -p 0 -n 128 -r 1 --no-warmup -o md > $OUT/trace-tg-$arm.log 2>&1
  env $E LD_PRELOAD="/opt/rocm/lib/libamdhip64.so $D/libktrace.so" KTRACE_SKIP=0 KTRACE_DIV=100 \
    $BIN/llama-bench $COMMON -p 3 -n 0 -r 100 --no-warmup -o md > $OUT/trace-pp3-$arm.log 2>&1
  echo "== traced $arm $(date -u +%T)"
done
# 2) speed, alternating
for arm in off on off on; do
  [[ $arm == off ]] && E="GGML_CUDA_RDNA4_OFF=all" || E="GGML_CUDA_RDNA4_OFF="
  echo "== $arm"
  env $E $BIN/llama-bench $COMMON -p 0 -n 256 -r 3 -o md 2>&1 | grep -E "tg256"
  env $E $BIN/llama-bench $COMMON -p 3 -n 0 -r 20 -o md 2>&1 | grep -E "pp3"
done
