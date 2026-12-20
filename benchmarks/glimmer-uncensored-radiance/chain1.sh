#!/usr/bin/env bash
# 2026-12-20: Q8_0 top-20 chat reference on llama.cpp (both cards), then Radiance W4A8 speed (drafter on / off) and KLD.
D="$(cd "$(dirname "$0")" && pwd)"; REPO=$HOME/code/local-llm-benchmarks
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== chain done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
[[ -f $D/chat-ref-q8-k20.json ]] || MODELS=$HOME/hf-src/glimmer-uncensored EXTRA="-dev ROCm0,ROCm1" K=20 \
  TEMPLATE_KWARGS='{"reasoning_effort": "low"}' python3 $REPO/benchmarks/chat-kld.py run glimmer-unc-Q8_0 \
  Muse-Glimmer-1.5-30B-Uncensored-Q8_0.gguf $D/chat-ref-q8-k20.json 2>&1 | tail -3
ARMS="rad-w4a8-tp1 rad-w4a8-tp1-nd" OUT=$D/run-w4a8b $D/compare.sh
OUT=$D/run-kld KLD_REF=$D/chat-ref-q8-k20.json ARMS="rad-w4a8-tp1" $D/compare.sh
