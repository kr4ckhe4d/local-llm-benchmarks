#!/usr/bin/env bash
# Nemotron-Labs-Cascade-3-30B-A3B (BF16 release) to Radiance with the cascade3-nemotronh branch's nemotronh
# plugin (~/code/radiance, built out of tree against stilldeadcode/radiance:2.11.0 by build-plugin.sh; nemotronh-cascade3.patch is the diff), which
# shadows the image's own through RADIANCE_HOME. Usage: [GPUS=0,1] [CALIB_DIR=..] convert.sh iq8r
set -eu
D="$(cd "$(dirname "$0")" && pwd)"; SRC=${SRC:-/mnt/fast/hf-src/cascade-3}; HOMEP=${HOMEP:-/mnt/fast/cascade3-build/home}
OUT=${OUT:-/mnt/fast/radiance-models/cascade-3}; R=$1; mkdir -p $OUT
IMG=${IMG:-stilldeadcode/radiance:2.11.0}
echo "== convert $R $(date -u +%T)"
EXTRA=(); ARGS=()
[[ -n ${CALIB_DIR:-} ]] && EXTRA+=(-v $CALIB_DIR:/calib:ro -e CALIB=/calib)
[[ -n ${GPUS:-} ]] && { EXTRA+=(-e ROCR_VISIBLE_DEVICES=$GPUS --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined
  --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)"); ARGS+=(--gpus $GPUS); }
docker run --rm --name rad-convert-cascade3-$R -v $SRC:/src:ro -v $OUT:/out -v $D:/r:ro -v $HOMEP:/plugins:ro \
  -e RADIANCE_HOME=/plugins:/opt/radiance/share/radiance "${EXTRA[@]}" \
  --entrypoint /opt/radiance/bin/rad-convert $IMG /src -o /out/cascade3-$R.rad \
  --recipe /r/cascade3-$R.recipe --tokenizer /src/tokenizer.json --chat-template /src/chat_template.jinja "${ARGS[@]}"
ls -la $OUT; echo "== done $R $(date -u +%T)"
