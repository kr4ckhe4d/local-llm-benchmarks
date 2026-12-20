#!/usr/bin/env bash
# 2026-12-20: IQ4R-V4 with its own int8-head sidecar: R9700 alone; both cards with the vision tower in RAM; KLD.
D="$(cd "$(dirname "$0")" && pwd)"; REPO=$HOME/code/local-llm-benchmarks
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== chain done $(date -u +%T)"' EXIT
ARMS="rad-iq4r-v4h8-tp1-ad rad-iq4r-v4h8-tp2-vr-ad rad-iq4r-v4-tp2-vr-ad" OUT=$D/run-iq4r $D/compare.sh
OUT=$D/run-kld KLD_REF=$D/chat-ref-q8-k20.json ARMS="rad-iq4r-v4h8-tp1" $D/compare.sh
