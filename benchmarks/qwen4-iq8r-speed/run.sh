#!/bin/bash
# run.sh: the regular Qwen4 IQ8R, setup of 2026-12-11 (preset-20261231.yaml) against the new one (preset-new.yaml), each started the way the router starts a preset, both cards.
# The new one first: accuracy against BF16, image and tools, thinking levels, recall at 245K tokens, the same odds while drafting as while reading. Then the saved coding turns and the
# standard speed test on both (../huihui-qwen4-speed/measure.sh), then MINUTES (12) of mixed traffic on the new one. Stops the router and always starts it again.
D=$(cd "$(dirname "$0")" && pwd); cd "$D" || exit 1; export MODEL=qwen4; SW=$HOME/llama.cpp/switch-model.sh
trap '"$SW" router > /tmp/switch-back.log 2>&1; echo "router back, all done $(date +%T)"' EXIT
"$SW" stop > /dev/null 2>&1; sleep 2
one() { echo "=== $1 $2 $(date +%T)"; mkdir -p "$1/$2"; YAML=../benchmarks/qwen4-iq8r-speed/$2 LABEL=$2 HOOK=$3 OUT=$D/$1/$2 "$D/../agent-eval/run-radiance-preset.sh"; sleep 2; }
CHECKS="kld vision think write needle" DEPTHS=245000 one run-checks preset-new "$D/../qwen4-speed/check-hooks.sh"
[ -s run-checks/preset-new/kld-preset-new.json ] || { echo "no accuracy result, stopping"; exit 1; }
one run-speed preset-new "$D/../huihui-qwen4-speed/measure.sh"
one run-speed preset-20261231 "$D/../huihui-qwen4-speed/measure.sh"
CHECKS=soak MINUTES=${MINUTES:-12} one run-soak preset-new "$D/../qwen4-speed/check-hooks.sh"
