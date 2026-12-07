#!/usr/bin/env bash
# prefill speed at depth, sparse FA off vs on (R9700 alone)
set -u
REPO=$HOME/code/local-llm-benchmarks; BIN=$HOME/llama.cpp-q4dec/build/bin
M=$HOME/llama.cpp/models/Qwen4-35B-A3B/UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf
export HIP_VISIBLE_DEVICES=1
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-bench; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for v in 0 1 0 1; do
  off=$([[ $v == 0 ]] && echo fa_sparse)
  echo "== GGML_CUDA_RDNA4_OFF=$off"
  GGML_CUDA_FA_SPARSE_RDNA=$v GGML_CUDA_RDNA4_OFF=$off LD_LIBRARY_PATH=$BIN $BIN/llama-bench -m $M -lm dio -lzm on -ngl 99 -ot per_layer_token_embd=CPU -fa 1 -ctk f16 -ctv f16 \
    -ub 1024 -b 2048 -p 2048 -n 0 -d 32768 -r 2 -o md 2>&1 | grep -oE "pp2048[^|]*\| +[0-9.]+ ± [0-9.]+"
done
