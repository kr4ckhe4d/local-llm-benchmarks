#!/usr/bin/env bash
# chain5.sh CHAIN4_PID: after the coding runs, the harness test with Flash, then with the router's Qwen4. Leaves the router up.
cd "$(dirname "$0")"; R=$HOME/code/local-llm-benchmarks/switch-model.sh
while kill -0 $1 2>/dev/null; do sleep 1; done; mv eval.sh.new eval.sh
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $R router nothink >/dev/null 2>&1; echo "== chain5 over $(date +%T)"' EXIT
$R stop >/dev/null; sleep 3; ./eval.sh harness; sleep 3
$R router nothink >/dev/null 2>&1; for _ in $(seq 60); do curl -sf -m3 http://127.0.0.1:8090/health >/dev/null && break; sleep 1; done
Q=qwen4-35B-A3B-radiance-iq6r-512k; curl -s -m300 http://127.0.0.1:8090/v1/chat/completions -H 'Content-Type: application/json' -d "{\"model\":\"$Q\",\"max_tokens\":16,\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}]}" >/dev/null
echo "== harness qwen4 $(date +%T)"; for i in 1 2; do python3 harness.py http://127.0.0.1:8090 $Q qwen4 2>&1; done
