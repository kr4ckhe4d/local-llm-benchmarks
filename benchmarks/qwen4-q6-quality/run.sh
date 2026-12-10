#!/usr/bin/env bash
# Qwen4-35B-A3B at ~6 bits: llama.cpp UD-Q6_K_XL against Radiance IQ6R, both scored against the Q8_0 GGUF with
# ../chat-kld.py (32 chat prompts, the Q8_0's greedy 160-token answers, teacher-forced, top-20 logprobs: Radiance
# serves at most 20). Stops the router; tp2.sh restarts it at the end.
set -u
B=$HOME/code/local-llm-benchmarks/benchmarks; O=$B/qwen4-q6-quality; cd $O
Q=Qwen4-35B-A3B
export K=20 EXTRA="--lazy-mode on -ot per_layer_token_embd=CPU --fit off"
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $HOME/code/local-llm-benchmarks/switch-model.sh router nothink >/dev/null 2>&1' EXIT
$HOME/code/local-llm-benchmarks/switch-model.sh stop >/dev/null; sleep 3
echo "== reference Q8_0 (both cards) $(date -u +%T)"
[[ -s ref-q8_0.json ]] || python3 $B/chat-kld.py run q8_0 $Q/Q8_0/$Q-Q8_0-00001-of-00002.gguf ref-q8_0.json | tail -2
echo "== llama.cpp UD-Q6_K_XL $(date -u +%T)"
[[ -s llama-ud-q6_k_xl.json ]] || python3 $B/chat-kld.py run llama-ud-q6_k_xl $Q/UD-Q6_K_XL/$Q-UD-Q6_K_XL-00001-of-00002.gguf llama-ud-q6_k_xl.json --ref ref-q8_0.json | tail -2
python3 $B/chat-kld.py cmp ref-q8_0.json llama-ud-q6_k_xl.json
echo "== Radiance IQ6R, router config (tp 2, table on NVMe) $(date -u +%T)"
ARMS="radiance-iq6r 0,1 2 - host-pool-mib=6656,ngram-placement=disk=/mnt/fast/radiance-ngram" KLD_REF=$O/ref-q8_0.json OUT=$O \
  $B/radiance-tp2/tp2.sh
echo "== all done $(date -u +%T)"
