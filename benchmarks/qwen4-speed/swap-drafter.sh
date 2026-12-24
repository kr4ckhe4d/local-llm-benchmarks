#!/bin/bash
# swap-drafter.sh NAME DIR: writes iq6r-df-NAME.rad, the 6-bit Qwen4 with the DFlash2 drafter of DIR (safetensors, the RadixArk layout) stored as
# the original one is (rotated int8, Radiance's own recipe). Every other weight is copied from iq6r-df-base.rad. CPU only, ~1.5 min, 53 GB.
D=/mnt/fast/radiance-models/qwen4-drafters; IMG=stilldeadcode/radiance:2.13.0; RECIPE=/opt/radiance/share/radiance/recipes/qwen4-35b-a3b-df2.recipe
docker run --rm --entrypoint rad-convert -v "${D}:${D}" -u "$(id -u):$(id -g)" $IMG --replace-draft "$D/iq6r-df-base.rad" "$2" --recipe $RECIPE -o "$D/iq6r-df-$1.rad" $3 2>&1 | grep -vE 'declines this machine' | tail -8
