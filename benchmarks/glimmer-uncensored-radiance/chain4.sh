#!/usr/bin/env bash
# 2026-12-20: llama.cpp Q4_K_M (R9700 + DFlash-2) speed and KLD vs the Q8_0 reference; Radiance W4A8 + int8 head with
# the adaptive window and an int8 KV cache.
D="$(cd "$(dirname "$0")" && pwd)"; REPO=$HOME/code/local-llm-benchmarks
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== chain done $(date -u +%T)"' EXIT
ARMS="llama-q4-df rad-w4a8h8-tp1-kv8-ad" OUT=$D/run-q4 $D/compare.sh
$REPO/switch-model.sh stop >/dev/null; sleep 3
MODELS=$HOME/hf-src/glimmer-uncensored EXTRA="-dev ROCm1" K=20 TEMPLATE_KWARGS='{"reasoning_effort": "low"}' \
  python3 $REPO/benchmarks/chat-kld.py run glimmer-unc-Q4_K_M Muse-Glimmer-1.5-30B-Uncensored-Q4_K_M.gguf $D/run-kld/kld-llama-q4.json \
  --ref $D/chat-ref-q8-k20.json 2>&1 | tail -2
python3 $REPO/benchmarks/chat-kld.py cmp $D/chat-ref-q8-k20.json $D/run-kld/kld-llama-q4.json
