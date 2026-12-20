#!/usr/bin/env bash
# Muse Glimmer 1.5 30B Uncensored to Radiance. Source: AtomicChat's Q8_0 GGUF, rebuilt as an HF BF16 checkpoint by
# gguf2hf.py (Radiance's GGUF reader has no muse-glimmer mapping), vision tower from Meta's BF16 release (unchanged by
# the edit), plus Meta's DFlash2 drafter (meta-models/Muse-Glimmer-1.5-30B-assistant). Radiance's own museglimmer
# recipes (as in v2.9.0). w4a8 / iq8r: data-free RTN on the CPU. iq4r-v4: GPTQ trellis codes; CALIB_DIR names the
# RADGRAM2 Grams from calib.sh + tools/calib_st2gram.py (the recipe reads them for the MLP), GPUS the cards GPTQ runs on.
# Image: stilldeadcode/radiance:2.9.0 (the router's).
# Usage: [SRC=..] [CALIB_DIR=..] [GPUS=0,1] convert.sh iq8r|w4a8|iq4r-v4
set -eu
D="$(cd "$(dirname "$0")" && pwd)"; SRC=${SRC:-$HOME/hf-src/glimmer-uncensored-hf}; DRAFT=$HOME/hf-src/glimmer-1.5-assistant
OUT=${OUT:-/mnt/fast/radiance-models/glimmer-uncensored}; R=$1; mkdir -p $OUT
echo "== convert $R $(date -u +%T)"
EXTRA=(); ARGS=()
[[ -n ${CALIB_DIR:-} ]] && EXTRA+=(-v $CALIB_DIR:/calib:ro -e CALIB=/calib)
[[ -n ${GPUS:-} ]] && { EXTRA+=(-e ROCR_VISIBLE_DEVICES=$GPUS --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined
  --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)"); ARGS+=(--gpus $GPUS); }
docker run --rm --name rad-convert-$R -v $SRC:/src:ro -v $DRAFT:/draft:ro -v $OUT:/out -v $D:/r:ro "${EXTRA[@]}" \
  --entrypoint /opt/radiance/bin/rad-convert stilldeadcode/radiance:2.9.0 /src -o /out/glimmer-unc-$R.rad \
  --recipe /r/museglimmer-30b-$R.recipe --draft-model /draft \
  --tokenizer /src/tokenizer.json --chat-template /src/chat_template.jinja \
  --set quantization_config.quant_method=compressed-tensors "${ARGS[@]}"
ls -la $OUT; echo "== done $R $(date -u +%T)"
