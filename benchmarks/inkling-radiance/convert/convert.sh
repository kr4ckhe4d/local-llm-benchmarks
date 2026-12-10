#!/usr/bin/env bash
# Inkling 2 Mini int8 (gostar77's recipe) + incoai's DFlash2 drafter, converted here with the image's rad-convert, since
# gostar77's published .rad carries the DSpark drafter that Radiance refuses. CPU only, no calibration.
set -eu
D="$(cd "$(dirname "$0")" && pwd)"; M=$HOME/radiance-models; SRC=$M/inkling-src; OUT=$M/inkling-i8-dflash2
mkdir -p $SRC/release $SRC/dflash2 $OUT
echo "== download $(date -u +%T)"
hf download thinkingmachines/Inkling-2-Mini --local-dir $SRC/release --exclude "mtp.safetensors" --exclude ".eval_results/*" | tail -1
hf download incoai/Inkling-2-Mini-DFlash2 --local-dir $SRC/dflash2 | tail -1
cp $D/inkling2-mini-i8-dflash2.recipe $OUT/
echo "== convert $(date -u +%T)"
docker run --rm --name rad-convert -v $SRC:/src:ro -v $OUT:/out -v $D:/r:ro --entrypoint /opt/radiance/bin/rad-convert \
  stilldeadcode/radiance:latest /src/release -o /out/inkling2-mini-i8-dflash2.rad --recipe /r/inkling2-mini-i8-dflash2.recipe \
  --draft-model /src/dflash2 --max-ctx 200000
ls -la $OUT; echo "== done $(date -u +%T)"
