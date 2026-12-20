#!/usr/bin/env bash
# KLD reference for Cascade 3: the llama.cpp Q8_0 (converted here from the BF16 release, the router's preset) answers
# chat-kld.py's prompts greedily with thinking off, top-20 logprobs (Radiance serves at most 20). Both cards by layers.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/cascade3-radiance
trap '$REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== router back $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
K=20 TEMPLATE_KWARGS='{"enable_thinking": false}' MODELS=$HOME/llama.cpp/models EXTRA="-dev ROCm0,ROCm1 -sm layer" \
  python3 $REPO/benchmarks/chat-kld.py run cascade3-q8 cascade-3/Nemotron-Labs-Cascade-3-30B-A3B-Q8_0.gguf $D/chat-ref-q8-k20.json
