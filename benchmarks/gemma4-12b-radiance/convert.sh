#!/usr/bin/env bash
# Gemma 4 12B (google/gemma-4-12B-it + its assistant draft model, sha256 checked against the HF LFS oids) converted
# with the image's rad-convert and Radiance's own recipes: gemma4-12b-i8g (int8 trunk, bf16 scale per 128 columns,
# data-free RTN) and gemma4-12b-bf16 (the release as is, a control for engine differences). CPU, no calibration.
# Usage: convert.sh i8g|bf16
set -eu
D="$(cd "$(dirname "$0")" && pwd)"; M=$HOME/radiance-models; SRC=$M/gemma4-12b-src; OUT=$M/gemma4-12b; R=$1
echo "== convert $R $(date -u +%T)"
docker run --rm --name rad-convert-$R -v $SRC:/src:ro -v $OUT:/out -v $D:/r:ro --entrypoint /opt/radiance/bin/rad-convert \
  stilldeadcode/radiance:latest /src/it -o /out/gemma4-12b-$R.rad --recipe /r/gemma4-12b-$R.recipe \
  --draft-model /src/assistant --set quantization_config.quant_method=compressed-tensors
ls -la $OUT; echo "== done $R $(date -u +%T)"
