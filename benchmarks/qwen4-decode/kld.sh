#!/usr/bin/env bash
# KL divergence of the fused hyper-connection mix against the same build without it (run's first argument 0: hc_mix in
# GGML_CUDA_RDNA4_OFF, or GGML_CUDA_FUSE_HC_MIX=0 for builds before the switches were merged).
# -ub 1 / -ub 3 so every pass takes the decode / verify-sized path where the fusion applies (it needs <= 3 tokens).
# wikitext-2 test, -c 512 (CTX), 8 chunks (CHUNKS). R9700 alone unless GPUS is set; MODEL overrides the Q6 (e.g. a Q8_0 base).
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode
BIN=${BIN:-$HOME/llama.cpp-q4dec/build/bin}
M=$HOME/llama.cpp/models/Qwen4-35B-A3B/UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf
F=$HOME/llama.cpp/kld/wikitext-2-raw/wiki.test.raw
B=/tmp/claude-1000/s/815955257559/scratchpad/q4-hcmix-base.kld
PID=""
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -f "$BIN/llama-perplexity"; }; done ) & MW=$!
# (the subshell cannot see PID, which is set after it forks)
trap 'kill $MW 2>/dev/null; [[ -n $PID ]] && kill $PID 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
run() {  # fuse ub extra...
  local fuse=$1 ub=$2; shift 2
  local off=${GGML_CUDA_RDNA4_OFF:-}; [[ $fuse == 0 ]] && off=${off:+$off,}hc_mix
  echo "== ${MODEL:+$(basename $MODEL) }GPUS=${GPUS:-1} GGML_CUDA_RDNA4_OFF=$off -ub $ub $*"
  HIP_VISIBLE_DEVICES=${GPUS:-1} GGML_CUDA_FUSE_HC_MIX=$fuse GGML_CUDA_RDNA4_OFF=$off LD_LIBRARY_PATH=$BIN $BIN/llama-perplexity -m ${MODEL:-$M} -f $F -c ${CTX:-512} --chunks ${CHUNKS:-8} -b ${CTX:-512} -ub $ub \
    --load-mode dio --lazy-mode on -ot per_layer_token_embd=CPU -ngl 99 --fit off -fa on "$@" > $D/kld-run.log 2>&1 & PID=$!
  wait $PID; PID=""
  grep -E "^Final estimate|Mean +PPL|Mean +KLD|99\.9% +KLD|Same top p|RMS Δp" $D/kld-run.log
}
if [[ -n ${RUNS:-} ]]; then eval "$RUNS"; else
run 0 1 --kl-divergence-base $B
run 1 1 --kl-divergence-base $B --kl-divergence
run 1 3 --kl-divergence-base $B --kl-divergence
run 0 3 --kl-divergence-base $B --kl-divergence
fi
rm -f $D/kld-run.log
