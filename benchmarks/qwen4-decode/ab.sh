#!/usr/bin/env bash
# A/B of a switch on llama.cpp Qwen4 decode (tg256, no drafter, R9700 alone), alternating off/on twice.
# MODEL=<gguf> replaces the Q6 file, GPUS=0,1 uses both cards (a Q8_0 needs them).
#   SW=small_k setsid nohup benchmarks/qwen4-decode/ab.sh > benchmarks/qwen4-decode/ab-<name>.log 2>&1 &
set -u
REPO=$HOME/code/local-llm-benchmarks
BIN=${BIN:-$HOME/llama.cpp-q4dec/build/bin}; SW=${SW:?switch name}
# SW is a name for GGML_CUDA_RDNA4_OFF (off = that name, on = empty); an old-style GGML_CUDA_* variable still works for
# builds before the switches were merged (off = 0, on = 1)
swenv() { if [[ $SW == GGML_* ]]; then echo "$SW=$1"; elif [[ $1 == 0 ]]; then echo "GGML_CUDA_RDNA4_OFF=$SW"; else echo "GGML_CUDA_RDNA4_OFF="; fi; }
M=${MODEL:-$HOME/llama.cpp/models/Qwen4-35B-A3B/UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf}
export HIP_VISIBLE_DEVICES=${GPUS:-1}
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-bench; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
(cd $BIN/../.. && git log -1 --format='llama.cpp %h %s' | cut -c1-90; git diff --stat | tail -1)
for v in ${VALS:-0 1 0 1}; do
  echo "== $(swenv $v)"
  env $(swenv $v) $BIN/llama-bench -m $M -lm dio -lzm on -ngl 99 -ot per_layer_token_embd=CPU -fa 1 -ctk f16 -ctv f16 ${BENCH:--p 0 -n 256} -r 3 -o md 2>&1 | grep -E "tg256|pp3"
done
