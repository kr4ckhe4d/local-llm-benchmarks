#!/bin/bash
# run.sh STAGE ARM...: the default Qwen4 preset with a 1M window (ARM.yaml: max-model-len 1048576 and a larger host pool, the rest as on the router), started the way the router starts a preset. Compare with ../qwen4-512k.
#   fit     what is reserved      checks  accuracy against BF16, image and tools, thinking, recall and speed at 250K to 1M
#   speed   the saved coding turns and the standard speed test (../huihui-qwen4-speed/measure.sh)      soak  MINUTES of mixed traffic
# Stops the router and always starts it again (KEEP=1: leaves it off).
D=$(cd "$(dirname "$0")" && pwd); cd "$D" || exit 1; export MODEL=qwen4; SW=$HOME/llama.cpp/switch-model.sh; st=$1; shift
[ "${KEEP:-}" ] || trap '"$SW" router > /tmp/switch-back.log 2>&1; echo "router back $(date +%T)"' EXIT
"$SW" stop > /dev/null 2>&1; sleep 2
one() { echo "=== $1 $2 $(date +%T)"; mkdir -p "$1/$2"; YAML=../benchmarks/qwen4-1m/$2 LABEL=$2 HOOK=$3 OUT=$D/$1/$2 "$D/../agent-eval/run-radiance-preset.sh"; sleep 2; }
for a in "$@"; do case $st in
    fit)    one run-fit $a "$D/../qwen4-512k/fit-hook.sh" ;;
    checks) CHECKS="${CHECKS:-kld vision think write needle}" DEPTHS=${DEPTHS:-250000,500000,750000,1000000} one run-checks $a "$D/../qwen4-speed/check-hooks.sh" ;;
    speed)  one run-speed $a "$D/../huihui-qwen4-speed/measure.sh" ;;
    soak)   CHECKS=soak MINUTES=${MINUTES:-5} one run-soak $a "$D/../qwen4-speed/check-hooks.sh" ;;
  esac; done
