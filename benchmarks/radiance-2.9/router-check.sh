#!/usr/bin/env bash
# Radiance 2.8.0 -> 2.9.0 (stilldeadcode/radiance:latest, 2026-12-12): each Radiance router preset through the router
# (:8090), one at a time: load + a known answer, the image's version from the container log, then engine-bench's decode
# test (8 replies, greedy, thinking off) to compare with the 2.8.0 write-ups.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/radiance-2.9; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
EB=$REPO/benchmarks/radiance-q6/engine-bench.py
for m in ${MODELS:-qwen4-35B-A3B-radiance-iq6r-128k qwen3.8-27B-radiance-iq8r-128k gemma4-12B-radiance-i8g-256k qwen4-35B-A3B-radiance-iq8r-128k}; do
  echo "== $m $(date -u +%T)"
  t0=$(date +%s)
  curl -s -m 600 http://127.0.0.1:8090/v1/chat/completions -H 'Content-Type: application/json' \
    -d "{\"model\":\"$m\",\"messages\":[{\"role\":\"user\",\"content\":\"What is 17 times 23? Answer with the number only.\"}],\"max_tokens\":200,\"temperature\":0,\"chat_template_kwargs\":{\"enable_thinking\":false}}" \
    | python3 -c 'import json,sys; d=json.load(sys.stdin); print("   answer", repr(d["choices"][0]["message"].get("content","")[:80]))' 2>&1
  echo "   first reply after $(( $(date +%s) - t0 )) s"
  c=$(docker ps --format '{{.Names}} {{.Image}}' | grep -i radiance | head -1); echo "   container: $c"
  docker logs ${c%% *} 2>&1 | grep -m1 -o 'radiance 2\.[0-9]*\.[0-9]*' | sed 's/^/   /'
  python3 $EB --host http://127.0.0.1:8090 --model $m --kwargs '{"enable_thinking": false}' --tests decode --json $O/$m.json 2>&1 | grep '^=='
done
echo "== done $(date -u +%T)"
