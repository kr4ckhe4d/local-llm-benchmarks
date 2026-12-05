#!/usr/bin/env bash
# First GPU run of the HIP port of YASAKANI's Inkling-2 Mini engine (branch hip-inkling2) on the R9700.
# verify (files), selfcheck standard path, selfcheck fast path, then speed with and without the drafter.
# Run detached:
#   setsid nohup benchmarks/yasakani/run-inkling-hip-smoke.sh > benchmarks/yasakani/run-inkling-hip-smoke.log 2>&1 &
# The router is stopped while YASAKANI holds the GPU and restarted at the end (EXIT trap).
set -u
REPO=$HOME/code/local-llm-benchmarks
Y=$HOME/code/yasakani/.venv/bin/yasakani
export YASAKANI_INK2_DLL=${YASAKANI_INK2_DLL:-$HOME/code/yasakani/build_hip_ink2/bin/libyskn_inkling2.so}
M=/mnt/fast/models/yasakani/inkling2-mini-quality
# The Inkling engine opens HIP device 0 whatever --device says (first run 2026-12-06 loaded onto the 16 GB RX 9070 XT
# and ran out of memory), so only the R9700 is made visible; it is then device 0 for the engine and for --device.
export HIP_VISIBLE_DEVICES=1
DEV=0
STEPS=${STEPS:-"verify self-std self-fast bench"}
PID=""

memwatch() {  # kill the yasakani process if MemAvailable < 8 GiB (big loads froze the PC before)
  while sleep 0.5; do
    a=$(awk '/MemAvailable/{print $2}' /proc/meminfo)
    if (( a < 8388608 )); then echo "$(date +%T) MemAvailable ${a}kB < 8GiB, killing"; [[ -n $PID ]] && kill -9 $PID; fi
  done
}
cleanup() {
  [[ -n $PID ]] && kill $PID 2>/dev/null
  kill $MW 2>/dev/null
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink
  echo "== done $(date -u +%FT%TZ)"
}
memwatch & MW=$!
trap cleanup EXIT
step() { echo; echo "== $* ($(date -u +%T))"; }
run() {  # run a yasakani command with a time limit, in the background so memwatch can kill it
  timeout 900 "$@" & PID=$!; wait $PID; echo "exit $?"; PID=""
}

(cd $HOME/code/yasakani && git log -1 --format='engine %h %s' | cut -c1-100)
echo "library $YASAKANI_INK2_DLL"
step "stop router"; $REPO/switch-model.sh stop; sleep 3
for s in $STEPS; do
  case $s in
    verify)    step "verify"; run $Y verify --model-dir $M ;;
    self-std)  step "selfcheck, standard path (--fast off)"; run $Y selfcheck --model-dir $M --device $DEV --fast off ;;
    self-fast) step "selfcheck, fast path (--fast on)"; run $Y selfcheck --model-dir $M --device $DEV --fast on ;;
    bench)     step "bench, fast path, draft auto"; run $Y bench --model-dir $M --device $DEV --fast on --runs 2
               step "bench, fast path, no draft"; run $Y bench --model-dir $M --device $DEV --fast on --no-draft --runs 2 ;;
  esac
done
