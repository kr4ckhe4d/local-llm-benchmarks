#!/usr/bin/env bash
# 2026-12-20: the calibrated IQ4R-V4 build (museglimmer-30b-iq4r-v4 recipe, GPTQ with calib.sh's Grams for the MLP):
# R9700 alone and both cards, bf16 head and the int8-head sidecar, adaptive draft window; then KLD vs the Q8_0.
D="$(cd "$(dirname "$0")" && pwd)"; REPO=$HOME/code/local-llm-benchmarks
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== chain done $(date -u +%T)"' EXIT
ARMS="rad-iq4r-v4-tp1-ad rad-iq4r-v4-tp2-ad rad-iq4r-v4h8-tp1-ad rad-iq4r-v4h8-tp2-ad" OUT=$D/run-iq4r $D/compare.sh
OUT=$D/run-kld KLD_REF=$D/chat-ref-q8-k20.json ARMS="${KLD_ARMS:-rad-iq4r-v4-tp1 rad-iq4r-v4h8-tp1}" $D/compare.sh
