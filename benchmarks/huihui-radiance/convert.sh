#!/usr/bin/env bash
# Huihui Inkling 2 Mini and huihui Qwen3.8-27B (abliterated) to Radiance 2.9.0, 2026-12-12.
#   ./convert.sh inkling  -- the stock router build's recipe (inkling-u6e.recipe = ../inkling-radiance/convert/trial-u6.recipe:
#                            rotated int8 attention and head, 6-bit trellis experts with no calibration, incoai's DFlash2
#                            at 4 bits), on both cards, then --add-vision from the same checkpoint.
#   ./convert.sh q38      -- StillDeadcode's q38-27b-iq8r recipe with gptq turned into rtn (q38-27b-iq8r-rtn.recipe),
#                            z-lab's DFlash2, on the CPU.
# Sources in /mnt/fast/hf/huihui-{inkling,q38}-src (release/ + dflash2/). The router is stopped for the run and
# restarted on exit; a MemAvailable watchdog kills the container below 3 GiB.
set -u
WHAT=$1; REPO=$HOME/code/local-llm-benchmarks; D=$(cd "$(dirname "$0")" && pwd); IMG=${IMG:-stilldeadcode/radiance:2.9.0}
( while sleep 1; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); if (( a < 3145728 )); then
    echo "MemAvailable ${a}kB, killing rad-convert" >&2; docker kill rad-convert >/dev/null 2>&1; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; docker rm -f rad-convert >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
GPU=(--device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined
     --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)")
run() { docker run --rm --name rad-convert --memory 22g --memory-swap 22g "${GPU[@]}" "$@"; }
case $WHAT in
inkling)
  S=/mnt/fast/hf/huihui-inkling-src; OUT=/mnt/fast/radiance-models/huihui-inkling-u6; mkdir -p $OUT
  cp $D/inkling-u6e.recipe $OUT/
  echo "== convert $(date -u +%T) $IMG"
  run -v $S:/src:ro -v $OUT:/out -v $D:/r:ro --entrypoint /opt/radiance/bin/rad-convert $IMG \
    /src/release -o /out/huihui-inkling2-mini-u6e-dflash2.rad --recipe /r/inkling-u6e.recipe \
    --draft-model /src/dflash2 --max-ctx 200000 --gpus 0,1 || exit 1
  echo "== add-vision $(date -u +%T)"
  run -v $S:/src:ro -v $OUT:/out --entrypoint /opt/radiance/bin/rad-convert $IMG \
    /src/release --add-vision /out/huihui-inkling2-mini-u6e-dflash2.rad -o /out/huihui-inkling2-mini-u6e-dflash2-vl.rad || exit 1
  rm -f $OUT/huihui-inkling2-mini-u6e-dflash2.rad ;;
q38)
  S=/mnt/fast/hf/huihui-q38-src; OUT=$HOME/radiance-models/huihui-qwen38-27b; mkdir -p $OUT
  cp $D/q38-27b-iq8r-rtn.recipe $OUT/
  echo "== convert $(date -u +%T) $IMG"
  run -v $S:/src:ro -v $OUT:/out -v $D:/r:ro --entrypoint /opt/radiance/bin/rad-convert $IMG \
    /src/release --draft-model /src/dflash2 --recipe /r/q38-27b-iq8r-rtn.recipe \
    --set quantization_config.quant_method=w8a8 --set quantization_config.fmt=fwht128 \
    -o /out/huihui-qwen3.8-27b-iq8r-rtn-dflash2.rad || exit 1 ;;
esac
echo "== exit ok $(date -u +%T)"; ls -la $OUT
