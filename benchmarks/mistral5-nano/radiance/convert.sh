#!/usr/bin/env bash
# Converts Mistral's own NemoChonk Nano release to a Radiance container with the recipe Radiance 2.13.0 ships: every trunk and
# drafting layer int8 (group 128), int8 head, a 2-bit draft head, the routed experts Mistral's MXFP4 bytes. The file served since
# 2026-12-19 came from the port's first version of that recipe, which left ffn_latent_out, ffn_down_shexp and the whole drafting
# layer at bf16. On the CPU only (no card is passed in), so it can run beside a server: CPUS=8 ./convert.sh [RECIPE] [OUT.rad]. The trellis recipes
# in this folder (/r/NAME.recipe) need the cards: GPUS=0,1 ./convert.sh ...
# SRC is a download of mistralai/NemoChonk-Nano-95B-A7B-Preview (63 GB, deleted again after the conversion), TOK its tokenizer as a
# Hugging Face tokenizer.json.
set -eu
R=${1:-/opt/radiance/share/radiance/recipes/nemochonk-nano-iq8r-head.recipe}; O=${2:-/mnt/fast/models/mistral5-nano-rad/nemochonk-nano-iq8r-g128.rad}
SRC=${SRC:-/mnt/fast/hf-src/nemochonk-nano}; TOK=${TOK:-$HOME/hf-src/nemochonk-tok}; RADIANCE=${RADIANCE:-$HOME/code/radiance}
TPL=$(mktemp -d); trap 'rm -rf "$TPL"' EXIT; git -C "$RADIANCE" show v2.13.0:deploy/chat-templates/mistrallarge5.jinja > "$TPL/mistrallarge5.jinja"
IMG=${IMG:-stilldeadcode/radiance:2.13.0}; D=$(dirname "$(readlink -f "$0")"); mkdir -p "$(dirname "$O")"
DEV=() WHERE=(--cpu); [[ -n ${GPUS:-} ]] && { WHERE=(--gpus "$GPUS"); DEV=(-e ROCR_VISIBLE_DEVICES="$GPUS" --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined
  --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)"); }
nice -n 19 docker run --rm --name rad-convert-m5 --cpus "${CPUS:-8}" --cpu-shares 128 -e OMP_NUM_THREADS="${CPUS:-8}" --user "$(id -u):$(id -g)" "${DEV[@]}" \
  -v "$SRC":/src:ro -v "$TOK":/tok:ro -v "$TPL":/tpl:ro -v "$D":/r:ro -v "$(dirname "$O")":/out --entrypoint /opt/radiance/bin/rad-convert "$IMG" \
  /src -o "/out/$(basename "$O")" --recipe "$R" --tokenizer /tok/tokenizer.json --chat-template /tpl/mistrallarge5.jinja \
  --set quantization_config.quant_method=w8a8 --set quantization_config.fmt=fwht128 "${WHERE[@]}" ${EXTRA:-}
