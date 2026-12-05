#!/usr/bin/env bash
# agent-eval of YASAKANI Qwen3.8-27B max-quality (HIP, R9700), 3 repeats. Run detached:
#   setsid nohup benchmarks/yasakani/run-agent-eval.sh > benchmarks/yasakani/run-agent-eval.log 2>&1 &
# Stages: verify -> selfcheck -> bench (quality, max-quality) -> llama.cpp matched bench (Qwen3.8 Q8_0 with/without MTP, Qwen4).
# The agent-eval is separate (run-agent-eval.sh) so the GPU is free sooner for the Qwen4 HIP port tests.
# The router is stopped while YASAKANI holds the GPU and restarted at the end (EXIT trap).
set -u
REPO=$HOME/code/local-llm-benchmarks
OUT=$REPO/benchmarks/yasakani
Y=$HOME/code/yasakani/.venv/bin/yasakani
DLL=$HOME/code/yasakani/build_hip/bin/libyskn.so
M=/mnt/fast/models/yasakani
DEV=1   # yasakani info: GPU 1 = Radeon AI PRO R9700 (GPU 0 = RX 9070 XT)
export YASAKANI_DLL=$DLL
SRV=""

memwatch() {  # kill the yasakani process if MemAvailable < 8 GiB (big loads froze the PC before)
  while sleep 0.5; do
    a=$(awk '/MemAvailable/{print $2}' /proc/meminfo)
    if (( a < 8388608 )); then echo "$(date +%T) MemAvailable ${a}kB < 8GiB, killing yasakani"; pkill -9 -f "yasakani/.venv/bin/yasakani"; fi
  done
}
cleanup() {
  [[ -n $SRV ]] && kill $SRV 2>/dev/null
  kill $MW 2>/dev/null
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink
  echo "== done $(date -u +%FT%TZ)"
}
memwatch & MW=$!
trap cleanup EXIT

step() { echo; echo "== $* ($(date -u +%T))"; }

step "stop router"; $REPO/switch-model.sh stop; sleep 3

step "agent-eval: serve max-quality on :8765"
$Y serve --model-dir $M/qwen38-max-quality --device $DEV --max-ctx 131072 --port 8765 > $OUT/serve.log 2>&1 & SRV=$!
for i in $(seq 600); do curl -sf -m2 http://127.0.0.1:8765/v1/models >/dev/null && break; sleep 1; done
curl -s -m2 http://127.0.0.1:8765/v1/models; echo
cd $REPO/benchmarks/agent-eval
python3 agent_eval.py run --host http://127.0.0.1:8765 --label yasakani-qwen3.8-27B-maxq --repeats 3
kill $SRV; wait $SRV 2>/dev/null; SRV=""

