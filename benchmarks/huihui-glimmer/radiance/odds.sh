#!/usr/bin/env bash
# odds.sh LABEL MODEL.rad [SIDECAR]: ../name-odds.py on a Radiance build, set up as the router serves Glimmer; port 8061, both cards
set -u; D=$(cd "$(dirname "$0")" && pwd); Y=$(mktemp /tmp/odds.XXXX.yaml); trap 'docker rm -f hh-odds >/dev/null 2>&1; rm -f $Y' EXIT
curl -sf -m3 http://127.0.0.1:8090/health >/dev/null && { echo "FAILED: the router is up"; exit 1; }
sed "s#^    model: .*#    model: $2#; s#^    weight-sidecar: .*#${3:+    weight-sidecar: $3}#" $D/huihui-glimmer.yaml > $Y; chmod 644 $Y
for i in $(seq 40); do (( $(cat /sys/bus/pci/devices/0000:03:00.0/mem_info_vram_used) < 1500000000 )) && break; sleep 0.5; done   # the card is free again
docker run -d --name hh-odds --network host --init --ulimit memlock=-1 --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
  -e ROCR_VISIBLE_DEVICES=0,1 -v /mnt/fast:/mnt/fast:ro -v $HOME/radiance-models:$HOME/radiance-models:ro -v $Y:/etc/radiance/radiance.yaml:ro ${IMAGE:-radiance:glimmer-whole-runs} --config /etc/radiance/radiance.yaml >/dev/null
for i in $(seq 240); do curl -sf -m2 http://127.0.0.1:8061/health >/dev/null && break; docker ps -q -f name=hh-odds | grep -q . || { docker logs hh-odds 2>&1 | grep -E '^E' | head -3; exit 1; }; sleep 0.5; done
${CMD:-env FORCE_TEMP=0 python3 $D/../name-odds.py score 8061} "$1"
