#!/usr/bin/env bash
set -u
REPO=$HOME/code/local-llm-benchmarks; BIN=$HOME/llama.cpp/build/bin
M=/mnt/fast/models/Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf
export HIP_VISIBLE_DEVICES=1
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for E in "" "GGML_CUDA_DISABLE_GRAPHS=1"; do
echo "== env: $E"
env $E $BIN/llama-completion -m $M -lm dio -lzm on -ngl 99 -fa on -ctk q8_0 -ctv q8_0 -c 4096 -no-cnv --temp 0 -n 200 --ignore-eos \
  -p "Write a long story about a lighthouse keeper." 2>&1 | grep -E 'graphs reused|eval time|CUDA graph|cuda_graph|disabling' | head
done
