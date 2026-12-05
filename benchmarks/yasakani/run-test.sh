#!/usr/bin/env bash
# YASAKANI 0.6.5 (HIP, gfx1201) vs llama.cpp on the R9700. Run detached:
#   setsid nohup benchmarks/yasakani/run-test.sh > benchmarks/yasakani/run-test.log 2>&1 &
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

for v in quality max-quality; do
  step "verify $v"; $Y verify --model-dir $M/qwen38-$v
done
for v in quality max-quality; do
  step "selfcheck $v"; $Y selfcheck --model-dir $M/qwen38-$v --device $DEV; echo "selfcheck exit $?"
done
for v in quality max-quality; do
  step "bench $v draft auto"; $Y bench --model-dir $M/qwen38-$v --device $DEV --max-ctx 32768 --runs 2 --json > $OUT/bench-$v-draft.json; tail -3 $OUT/bench-$v-draft.json
  step "bench $v no draft";   $Y bench --model-dir $M/qwen38-$v --device $DEV --max-ctx 32768 --runs 2 --no-draft --json > $OUT/bench-$v-nodraft.json; tail -3 $OUT/bench-$v-nodraft.json
  step "bench $v edit";       $Y bench --model-dir $M/qwen38-$v --device $DEV --max-ctx 32768 --edit 2>&1 | tee $OUT/bench-$v-edit.txt
done

step "llama.cpp matched bench"
$REPO/switch-model.sh router nothink; sleep 5
for p in qwen3.8-27B-q8-32k qwen3.8-27B-q8-32k-nomtp qwen4-35B-A3B-q6-vision-128k; do
  step "llama.cpp $p"; python3 $OUT/llama_bench_match.py --model $p --json $OUT/llama-$p.json
done
