#!/usr/bin/env bash
# After all.sh (pid 1392245) exits: the llama.cpp KLD arm again with full output (it hit an HTTP 503 in all.sh), then
# compare-hp.sh (both cards, int8 KV, host pool) for speed and KLD.
D=$HOME/code/local-llm-benchmarks/benchmarks/qwen38-27b-radiance; REPO=$HOME/code/local-llm-benchmarks
while kill -0 1392245 2>/dev/null; do sleep 15; done
echo "== llama KLD rerun $(date -u +%T)"
$REPO/switch-model.sh stop >/dev/null; sleep 3
LOGDIR=$D/run-kld FLAGS="-ngl 99 -np 1 -c 8192 -fa on --load-mode dio --chat-template-file $REPO/templates/qwen38-late-system.jinja --jinja" \
  K=20 TEMPLATE_KWARGS='{"enable_thinking": false}' python3 $REPO/benchmarks/chat-kld.py run qwen3.8-27B-Q8_0-llama \
  Qwen3.8-27B-Q8_0.gguf $D/run-kld/kld-llama.json --ref $D/chat-ref-bf16.json 2>&1 | tail -40
[[ -s $D/run-kld/kld-llama.json ]] && python3 $REPO/benchmarks/chat-kld.py cmp $D/chat-ref-bf16.json $D/run-kld/kld-llama.json
OUT=$D/run-speed-hp $D/compare-hp.sh
OUT=$D/run-kld-hp KLD_REF=$D/chat-ref-bf16.json $D/compare-hp.sh
echo "== after done $(date -u +%T)"
