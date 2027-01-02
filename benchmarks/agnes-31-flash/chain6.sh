#!/usr/bin/env bash
# chain6.sh CHAIN5_PID: after the harness test, Qwen4's 63 coding runs again on the router's own Radiance build, thinking off, the same settings as Flash's: the old 50/63 is from llama.cpp.
cd "$(dirname "$0")"; while kill -0 $1 2>/dev/null; do sleep 1; done; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || { echo "FAILED: router down"; exit 1; }
python3 ../agent-eval/agent_eval.py run --host http://127.0.0.1:8090 --model qwen4-35B-A3B-radiance-iq6r-512k --label qwen4-35B-A3B-iq6r-fast --repeats 3 --resume > run/agent-eval-qwen4.log 2>&1; grep "runs pass" run/agent-eval-qwen4.log || tail -3 run/agent-eval-qwen4.log; echo "== chain6 over $(date +%T)"
