#!/bin/bash
# run.sh STAGE ARM...: the three Qwen4 presets with a 512K window (NAME-512k.yaml: i8 KV) against the ones on the router (NAME-256k.yaml, bf16 KV), each started the way the router starts a preset.
#   fit     what is reserved      checks  accuracy against BF16, image and tools, thinking, reading = writing, recall and speed at 250K and ~500K
#   speed   the saved coding turns and the standard speed test (../huihui-qwen4-speed/measure.sh)      soak  MINUTES of mixed traffic
# Stops the router and always starts it again (KEEP=1: leaves it off).
D=$(cd "$(dirname "$0")" && pwd); cd "$D" || exit 1; export MODEL=qwen4; SW=$HOME/llama.cpp/switch-model.sh; st=$1; shift
[ "${KEEP:-}" ] || trap '"$SW" router > /tmp/switch-back.log 2>&1; echo "router back $(date +%T)"' EXIT
"$SW" stop > /dev/null 2>&1; sleep 2
one() { echo "=== $1 $2 $(date +%T)"; mkdir -p "$1/$2"; YAML=../benchmarks/qwen4-512k/$2 LABEL=$2 HOOK=$3 OUT=$D/$1/$2 "$D/../agent-eval/run-radiance-preset.sh"; sleep 2; }
for a in "$@"; do r=$D/../qwen4-q6-quality/chat-ref-bf16.json; [[ $a == huihui* ]] && r=$D/../huihui-qwen4-speed/chat-ref-bf16.json
  case $st in
    fit)    one run-fit $a "$D/fit-hook.sh" ;;
    checks) REF=$r CHECKS="${CHECKS:-kld vision think write needle}" DEPTHS=${DEPTHS:-250000,500000} one run-checks $a "$D/../qwen4-speed/check-hooks.sh" ;;
    speed)  one run-speed $a "$D/../huihui-qwen4-speed/measure.sh" ;;
    soak)   CHECKS=soak MINUTES=${MINUTES:-10} one run-soak $a "$D/../qwen4-speed/check-hooks.sh" ;;
  esac; done
