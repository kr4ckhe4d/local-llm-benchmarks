#!/usr/bin/env bash
# Every file against the BF16 chat reference made on a Modal H200 (../qwen4-bf16-kld/modal_kld.py chatref):
# llama.cpp Q8_0, UD-Q6_K_XL, UD-IQ4_XS, and Radiance IQ6R in the router's config. Top-20, as in run.sh.
# Stops the router; tp2.sh restarts it at the end.
set -u
B=$HOME/code/local-llm-benchmarks/benchmarks; O=$B/qwen4-q6-quality; cd $O; Q=Qwen4-35B-A3B; R=chat-ref-bf16.json
export K=20 EXTRA="--lazy-mode on -ot per_layer_token_embd=CPU --fit off"
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $HOME/code/local-llm-benchmarks/switch-model.sh router nothink >/dev/null 2>&1' EXIT
$HOME/code/local-llm-benchmarks/switch-model.sh stop >/dev/null; sleep 3
for f in Q8_0 UD-Q6_K_XL UD-IQ4_XS; do
  echo "== llama.cpp $f $(date -u +%T)"
  python3 $B/chat-kld.py run qwen4-$f $Q/$f/$Q-$f-00001-of-00002.gguf bf16-llama-$f.json --ref $R | tail -1
  python3 $B/chat-kld.py cmp $R bf16-llama-$f.json
done
echo "== Radiance IQ6R, router config $(date -u +%T)"
mkdir -p bf16-radiance
ARMS="radiance-iq6r 0,1 2 - host-pool-mib=6656,ngram-placement=disk=/mnt/fast/radiance-ngram" KLD_REF=$O/$R OUT=$O/bf16-radiance \
  $B/radiance-tp2/tp2.sh
echo "== all done $(date -u +%T)"
