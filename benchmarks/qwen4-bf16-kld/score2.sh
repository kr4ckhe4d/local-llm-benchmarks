#!/usr/bin/env bash
# Second pass of score.sh for the quants too big to load with kld-test.sh's defaults. 2026-12-10: UD-Q6_K_XL with
# the default mmap load sat 29 min at 27 GB locked RSS (of 30) with both GPUs idle and was killed.
# These load like the router preset does: per-layer embedding table (the 15-20 GiB tensor) in system RAM, -lm none,
# --fit off; each run in a memory-capped scope with a MemAvailable watchdog (oom-big-loads-30gb memory).
#   setsid nohup benchmarks/qwen4-bf16-kld/score2.sh > benchmarks/qwen4-bf16-kld/score2.log 2>&1 &
set -u
B=$HOME/code/local-llm-benchmarks
export BASE_FILE=$HOME/llama.cpp/kld/qwen4-35B-A3B-bf16.kld
M=Qwen4-35B-A3B
FLAGS="-ngl 99 -lm none -ot per_layer_token_embd=CPU --fit off"
MIN_AVAIL_KB=$((5 * 1024 * 1024))
trap 'echo "$(date -u +%T) restarting router"; $B/switch-model.sh start' EXIT

watchdog() {  # kill the scoring process if free RAM runs low; started per run, stopped after it
  while sleep 2; do
    a=$(awk '/MemAvailable/{print $2}' /proc/meminfo)
    if (( a < MIN_AVAIL_KB )); then
      echo "WATCHDOG $(date -u +%T): MemAvailable $((a/1024)) MiB, killing llama-perplexity"
      pkill -9 -x llama-perplexit   # comm is truncated to 15 chars
    fi
  done
}

run() {  # label model [env]
  echo "#### $1 $(date -u +%T)"
  watchdog & W=$!
  env ${3:-} systemd-run --user --scope -q -p MemoryMax=25G -p MemorySwapMax=0 \
    $B/benchmarks/kld-test.sh score "$1" "$2" 200 "$FLAGS"
  echo "rc=$? $(date -u +%T)"
  kill $W 2>/dev/null; wait $W 2>/dev/null
}

$B/switch-model.sh stop; sleep 5
run qwen4-35B-A3B-UD-Q6_K_XL "$M/UD-Q6_K_XL/$M-UD-Q6_K_XL-00001-of-00002.gguf" GGML_CUDA_RDNA4_OFF=all
run qwen4-35B-A3B-Q8_0 "$M/Q8_0/$M-Q8_0-00001-of-00002.gguf" GGML_CUDA_RDNA4_OFF=all
run qwen4-35B-A3B-UD-Q6_K_XL/served-kernels "$M/UD-Q6_K_XL/$M-UD-Q6_K_XL-00001-of-00002.gguf"
echo "#### done $(date -u +%T)"
