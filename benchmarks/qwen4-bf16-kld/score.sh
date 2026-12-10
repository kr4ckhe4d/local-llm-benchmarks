#!/usr/bin/env bash
# Scores the local Qwen4-35B-A3B quants against the BF16 base logits made on a Modal H200 (modal_kld.py).
# Detached, one model at a time, router stopped for the duration and restarted on exit:
#   setsid nohup benchmarks/qwen4-bf16-kld/score.sh > benchmarks/qwen4-bf16-kld/score.log 2>&1 &
# Headline runs use GGML_CUDA_RDNA4_OFF=all (upstream kernels, the same math as the CUDA base); one extra run of the
# served quant with the qwen4-decode kernels on shows what the router actually serves.
set -u
B=$HOME/code/local-llm-benchmarks
export BASE_FILE=$HOME/llama.cpp/kld/qwen4-35B-A3B-bf16.kld
M=Qwen4-35B-A3B
trap 'echo "$(date -u +%T) restarting router"; $B/switch-model.sh start' EXIT
[ "$(stat -c %s "$BASE_FILE")" = 25329457620 ] || { echo "base file missing or short"; exit 2; }
$B/switch-model.sh stop; sleep 5
for q in UD-IQ4_XS UD-Q6_K_XL Q8_0; do
  echo "#### $q $(date -u +%T)"
  GGML_CUDA_RDNA4_OFF=all $B/benchmarks/kld-test.sh score qwen4-35B-A3B-$q "$M/$q/$M-$q-00001-of-00002.gguf" 200 "-ngl 99"
done
echo "#### UD-Q6_K_XL, qwen4-decode kernels on (as served) $(date -u +%T)"
$B/benchmarks/kld-test.sh score qwen4-35B-A3B-UD-Q6_K_XL/served-kernels "$M/UD-Q6_K_XL/$M-UD-Q6_K_XL-00001-of-00002.gguf" 200 "-ngl 99"
echo "#### done $(date -u +%T)"
