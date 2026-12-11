#!/usr/bin/env bash
# Speed (compare.sh), then a top-20 chat reference from the BF16 GGUF on llama.cpp (R9700), then each Radiance arm
# scored against it. Restarts the router on exit.
D="$(cd "$(dirname "$0")" && pwd)"; REPO=$HOME/code/local-llm-benchmarks
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== all done $(date -u +%T)"' EXIT
OUT=$D/run-speed $D/compare.sh
$REPO/switch-model.sh stop >/dev/null; sleep 3
[[ -f $D/chat-ref-bf16-k20.json ]] || HIP_VISIBLE_DEVICES=1 K=20 python3 $REPO/benchmarks/chat-kld.py run gemma4-12B-BF16 \
  gemma-4-12B-it-BF16.gguf $D/chat-ref-bf16-k20.json 2>&1 | tail -3
OUT=$D/run-kld KLD_REF=$D/chat-ref-bf16-k20.json ARMS="rad-i8g rad-bf16" $D/compare.sh
