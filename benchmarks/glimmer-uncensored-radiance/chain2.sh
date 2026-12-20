#!/usr/bin/env bash
# 2026-12-20: IQ8R on both cards and the W4A8 + int8 lm_head sidecar, drafter window fixed / adaptive; then KLD vs Q8_0.
D="$(cd "$(dirname "$0")" && pwd)"; REPO=$HOME/code/local-llm-benchmarks; R8=$HOME/radiance-models/glimmer-uncensored
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== chain done $(date -u +%T)"' EXIT
RAD=$R8 ARMS="rad-iq8r-tp2 rad-iq8r-tp2-ad" OUT=$D/run-iq8r $D/compare.sh
ARMS="rad-w4a8h8-tp1 rad-w4a8h8-tp1-ad" OUT=$D/run-w4a8h8 $D/compare.sh
RAD=$R8 OUT=$D/run-kld KLD_REF=$D/chat-ref-q8-k20.json ARMS="rad-iq8r-tp2" $D/compare.sh
OUT=$D/run-kld KLD_REF=$D/chat-ref-q8-k20.json ARMS="rad-w4a8h8-tp1" $D/compare.sh
