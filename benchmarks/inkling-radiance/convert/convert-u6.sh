#!/usr/bin/env bash
# Inkling 2 Mini for Radiance 2.9.0 at near-int8 fidelity, 2026-12-12: rotated int8 attention and head (gostar77's
# rules), the routed experts as 6-bit IQR (trial-u6.recipe: trellis GPTQ without calibration, i.e. an identity
# Hessian), incoai's DFlash2 drafter at IQ4R-V4's rules. The release's NVFP4 experts are 4-bit, so 6 bits keep them
# close; 2.9.0 serves experts only as IQR or bf16. Text only (no --add-vision). Quantised on both cards (--gpus),
# so the router is stopped for the run and restarted on exit. Output on /mnt/fast (/ is nearly full).
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$(cd "$(dirname "$0")" && pwd); M=$HOME/radiance-models
OUT=${OUT:-/mnt/fast/radiance-out/inkling-u6}; IMG=${IMG:-stilldeadcode/radiance:2.9.0}; mkdir -p $OUT
( while sleep 1; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); if (( a < 3145728 )); then
    echo "MemAvailable ${a}kB, killing rad-convert" >&2; docker kill rad-convert >/dev/null 2>&1; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; docker rm -f rad-convert >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
cp $D/trial-u6.recipe $OUT/inkling2-mini-i8-u6e-dflash2.recipe
echo "== convert $(date -u +%T) $IMG"
docker run --rm --name rad-convert --memory 22g --memory-swap 22g \
  --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
  --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
  -v $M/inkling-src:/src:ro -v $OUT:/out -v $D:/r:ro --entrypoint /opt/radiance/bin/rad-convert \
  $IMG /src/release -o /out/inkling2-mini-i8-u6e-dflash2.rad --recipe /r/trial-u6.recipe \
  --draft-model /src/dflash2 --max-ctx 200000 --gpus 0,1 ${EXTRA:-}
echo "== exit $? $(date -u +%T)"; ls -la $OUT
