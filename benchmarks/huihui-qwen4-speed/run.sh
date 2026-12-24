#!/bin/bash
# run.sh OUT ARM [ARM ...]: one server per setup (ARM.yaml in this folder), started the way the router starts a preset, each timed with measure.sh (REPS, SHORT, CHECKS there).
# The router must be off and is left off. A setup that ends early does not stop the others.
D=$(cd "$(dirname "$0")" && pwd); O=$(realpath -m "$1"); shift; mkdir -p "$O"
for a in "$@"; do echo "=== $a $(date +%T)"
  YAML=../benchmarks/huihui-qwen4-speed/$a MODEL=${MODEL:-huihui-qwen4} LABEL=$a HOOK=${HOOK:-$D/measure.sh} OUT=$O/$a "$D/../agent-eval/run-radiance-preset.sh"; sleep 2; done
echo "=== all done $(date +%T)"
