#!/usr/bin/env bash
# run-all.sh EFFORT [picture-test.py options]: the picture test on every router model that takes pictures, one after the other
cd "$(dirname "$0")"; E=${1:?none, low, medium or high}; shift
for m in ${MODELS:-qwen4-35B-A3B-radiance-iq6r-256k qwen4-35B-A3B-radiance-iq8r-256k huihui-qwen4-35B-A3B-abliterated-radiance-iq6r-256k inkling-2-mini-radiance-u6e-256k huihui-inkling-2-mini-abliterated-radiance-u6e-256k \
  gemma4-12B-radiance-i8g-256k mistral5-nano-radiance-iq8r-256k muse-glimmer-1.5-uncensored-radiance-iq4r-256k bonsai2.5-27B-ternary-vision-256k}; do
  date +%T; timeout 3000 python3 picture-test.py "$m" "$E" "$@" || echo "$m: failed"
done; date +%T; echo finished
