#!/usr/bin/env bash
# convert.sh: Agnes 3.1 Flash (BF16, /mnt/fast/agnes/src) to Radiance at 6 bits. GPTQ on both cards, Grams from calib.sh. The router must be down.
set -eu; . "$(dirname "$0")/lib.sh"; router_down; CALIB=${CALIB:-$W/calib}; O=/mnt/fast/radiance-models/agnes-flash; F=${F:-agnes-3.1-flash-iq6r.rad}; mkdir -p $O; watchdog rad-convert
echo "== convert $(date +%T)"
docker run --rm --name rad-convert -u $(id -u):$(id -g) "${GPU[@]}" -e ROCR_VISIBLE_DEVICES=0,1 -e CALIB=$CALIB -v $W:$W:ro -v $O:$O -v "$D:$D:ro" --entrypoint /opt/radiance/bin/rad-convert $IMG \
  $W/view -o $O/$F --recipe "$D/${RECIPE:-agnes-iq6r.recipe}" --max-ctx 262144 --gpus 0,1 ${EXTRA:-}
ls -la $O; echo "== done $(date +%T)"
