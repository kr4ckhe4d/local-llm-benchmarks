#!/usr/bin/env bash
# agent-eval of YASAKANI Qwen3.8-27B max-quality (14.6 GiB) on the shipped HIP build (R9700), 3 repeats, sampled as the
# llama.cpp baseline (results/qwen3.8-27B-q6: temp 1.0, top-p 0.95, top-k 20, also YASAKANI's Qwen3.8 default; the SHEAD
# drafter works with sampling). Same harness, tasks and limits. Run detached:
#   setsid nohup benchmarks/yasakani/run-agent-eval-qwen38.sh > benchmarks/yasakani/run-agent-eval-qwen38.log 2>&1 &
# The router is stopped while YASAKANI holds the GPU and restarted at the end (EXIT trap).
set -u
REPO=$HOME/code/local-llm-benchmarks
OUT=$REPO/benchmarks/yasakani
Y=$HOME/code/yasakani/.venv/bin/yasakani
export YASAKANI_DLL=$HOME/code/yasakani/build_hip/bin/libyskn.so
M=/mnt/fast/models/yasakani/qwen38-max-quality
DEV=1   # yasakani info: GPU 1 = Radeon AI PRO R9700
PORT=8765
LABEL=${LABEL:-yasakani-qwen3.8-27B-maxq-hip}
SRV=""

memwatch() {  # kill the yasakani server if MemAvailable < 8 GiB (big loads froze the PC before)
  while sleep 0.5; do
    a=$(awk '/MemAvailable/{print $2}' /proc/meminfo)
    if (( a < 8388608 )); then echo "$(date +%T) MemAvailable ${a}kB < 8GiB, killing server"; [[ -n $SRV ]] && kill -9 $SRV; fi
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
step "serve Qwen3.8 max-quality (shipped HIP build) on :$PORT"
(cd $HOME/code/yasakani && git log -1 --format='engine %h %s' | cut -c1-100)
for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 2; done
$Y serve --model-dir $M --device $DEV --max-ctx 131072 --port $PORT > $OUT/serve-qwen38.log 2>&1 & SRV=$!
for i in $(seq 600); do grep -q "^ready:" $OUT/serve-qwen38.log && break   # /v1/models answers while still loading
  kill -0 $SRV 2>/dev/null || { echo "server died"; tail $OUT/serve-qwen38.log; exit 1; }; sleep 1; done
curl -s -m2 http://127.0.0.1:$PORT/v1/models; echo
cd $REPO/benchmarks/agent-eval
python3 agent_eval.py run --host http://127.0.0.1:$PORT --label $LABEL --repeats 3 --temperature 1.0 --top-p 0.95 --top-k 20
