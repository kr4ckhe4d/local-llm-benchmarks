#!/usr/bin/env bash
# agent-eval of YASAKANI Qwen4-35B-A3B max-quality on the HIP port (R9700), 3 repeats. The server's default is greedy
# (temperature 0), the only setting where DFlash2 drafts; AE_ARGS sends sampling settings with every request.
# Same harness, tasks and limits as results/qwen4-35B-A3B-q6 (llama.cpp UD-Q6_K_XL). Run detached:
#   setsid nohup benchmarks/yasakani/run-agent-eval-qwen4.sh [label] [tasks...] > benchmarks/yasakani/run-agent-eval-qwen4.log 2>&1 &
# The router is stopped while YASAKANI holds the GPU and restarted at the end (EXIT trap).
set -u
REPO=$HOME/code/local-llm-benchmarks
OUT=$REPO/benchmarks/yasakani
Y=$HOME/code/yasakani/.venv/bin/yasakani
export YASAKANI_QWEN4_DLL=$HOME/code/yasakani/build_hip_q4/bin/libyskn_qwen4.so
M=/mnt/fast/models/yasakani/qwen4
DEV=1   # yasakani info: GPU 1 = Radeon AI PRO R9700
PORT=8765
LABEL=${1:-yasakani-qwen4-maxq-hip}; shift || true
REPEATS=${REPEATS:-3}
AE_ARGS=${AE_ARGS:-}   # extra agent_eval.py run options, e.g. "--temperature 1.0 --top-p 0.95 --top-k 20" (YASAKANI serves Qwen4 greedy otherwise)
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
step "serve Qwen4 max-quality (HIP) on :$PORT"
(cd $HOME/code/yasakani && git log -1 --format='engine %h %s' | cut -c1-100)
for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 2; done   # a previous server may still be closing
$Y serve --model-dir $M --device $DEV --ple-mode mmap --max-ctx 131072 --port $PORT > $OUT/serve-qwen4.log 2>&1 & SRV=$!
for i in $(seq 600); do grep -q "^ready:" $OUT/serve-qwen4.log && break; kill -0 $SRV 2>/dev/null || { echo "server died"; tail $OUT/serve-qwen4.log; exit 1; }; sleep 1; done
grep -E "plan|drafter|ready" $OUT/serve-qwen4.log
cd $REPO/benchmarks/agent-eval
if (( $# > 0 )); then
  python3 agent_eval.py run --host http://127.0.0.1:$PORT --label $LABEL --repeats $REPEATS $AE_ARGS --tasks "$@"
else
  python3 agent_eval.py run --host http://127.0.0.1:$PORT --label $LABEL --repeats $REPEATS $AE_ARGS
fi
if [[ -z ${SKIP_CQ:-} ]]; then
  step "code-quality, thinking off, temp 0, --max-tokens 30000 (as results for the llama.cpp Q6)"
  python3 $REPO/benchmarks/code-quality-test.py --host http://127.0.0.1:$PORT --label $LABEL --max-tokens 30000 --show-code \
    | tee $OUT/code-quality-qwen4-maxq-hip.txt
fi
