#!/usr/bin/env bash
# Waits until no Radiance container has served a request for 5 minutes, then speed (compare.sh), then, once
# chatref.sh has fetched chat-ref-bf16.json (up to 3 h), each arm's KLD against it. Restarts the router on exit.
D="$(cd "$(dirname "$0")" && pwd)"; REPO=$HOME/code/local-llm-benchmarks
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== all done $(date -u +%T)"' EXIT
while :; do
  c=$(docker ps --format '{{.Names}}' | grep '^radiance-router' | head -1)
  [[ -z $c ]] && break
  [[ $(docker logs --since 300s "$c" 2>&1 | grep -c -E '^I req ') == 0 ]] && break
  sleep 60
done
echo "== router idle, starting $(date -u +%T)"
OUT=$D/run-speed $D/compare.sh
for i in $(seq 180); do [[ -s $D/chat-ref-bf16.json ]] && break; sleep 60; done
[[ -s $D/chat-ref-bf16.json ]] || { echo "no BF16 reference after 3 h"; exit 1; }
OUT=$D/run-kld KLD_REF=$D/chat-ref-bf16.json $D/compare.sh
