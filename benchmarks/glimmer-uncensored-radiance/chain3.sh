#!/usr/bin/env bash
# 2026-12-20: IQ8R quality (both cards, vision tower in RAM, drafter off, 16K: the 16 GB card cannot hold its IQ8R half with
# the tower and drafter), KLD vs the Q8_0 reference, then its speed in that form.
D="$(cd "$(dirname "$0")" && pwd)"; REPO=$HOME/code/local-llm-benchmarks; R8=$HOME/radiance-models/glimmer-uncensored
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== chain done $(date -u +%T)"' EXIT
export RAD=$R8 CTX=16384 EXTRA_YAML="    vision-tower-placement: ram"
OUT=$D/run-kld KLD_REF=$D/chat-ref-q8-k20.json ARMS="rad-iq8r-tp2-nd" $D/compare.sh
TESTS=decode,prefill ARMS="rad-iq8r-tp2-nd" OUT=$D/run-iq8r $D/compare.sh
