#!/usr/bin/env bash
# Second prefill check: the first Hyperloom test (own build, prefill measured after 8 decode requests) got 3.0K tok/s,
# the stock 2.9.0 image (prefill first) 11.5-12K. Each arm here measures both orders: own = the source build in the
# hyperloom-radiance container, stock = stilldeadcode/radiance:2.9.0. Both E4M3, router config. Restarts the router.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/hyperloom-radiance; O=$D/calib2-$(date +%Y%m%d-%H%M); mkdir -p $O
M=$HOME/radiance-models/iq6r; NG=/mnt/fast/radiance-ngram; CK=$HOME/radiance-models/checkpoints; P=8071; N=radiance-calib
Y=$(ls -d $D/calib-*/e4m3.yaml | tail -1); sed "s/port: 8060/port: $P/" $Y > $O/e4m3.yaml
cleanup() { docker rm -f $N >/dev/null 2>&1; docker exec hyperloom-radiance pkill -9 -f '/opt/radiance/bin/radiance' 2>/dev/null
  $REPO/switch-model.sh router >/dev/null 2>&1; echo "== done, router restarted"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
up() { for i in $(seq 900); do curl -sf -m2 http://127.0.0.1:$P/v1/models >/dev/null && { echo "   up after ${i}s"; return; }; sleep 1; done; echo "   never came up"; }
measure() {
  echo "-- prefill first"; python3 $D/prefill-probe.py $P
  echo "-- radbench --quick (decode, then prefill)"; python3 $D/scripts/radbench.py http://127.0.0.1:$P qwen4-iq6r $O/$1.json --quick | grep -E "^(prefill|==)"
  echo "-- prefill again, after decode"; python3 $D/prefill-probe.py $P
}
for arm in ${ARMS:-own stock}; do
  echo "== $arm $(date -u +%T)"
  if [[ $arm == own ]]; then
    docker exec -i hyperloom-radiance sh -c 'cat > /tmp/calib-e4m3.yaml' < $O/e4m3.yaml
    docker exec -d -e ROCR_VISIBLE_DEVICES=0,1 -e RADIANCE_HC_QUANT_E4M3=1 hyperloom-radiance \
      sh -c "/opt/radiance/bin/radiance --config /tmp/calib-e4m3.yaml > /tmp/calib-server-own.log 2>&1"
  else
    docker run -d --name $N --network host --init --ulimit memlock=-1 --device /dev/kfd --device /dev/dri \
      --security-opt seccomp=unconfined --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
      -e ROCR_VISIBLE_DEVICES=0,1 -e RADIANCE_HC_QUANT_E4M3=1 -v $M:$M:ro -v $NG:$NG:ro -v $CK:$CK -v $O/e4m3.yaml:/etc/radiance/radiance.yaml:ro \
      stilldeadcode/radiance:2.9.0 --config /etc/radiance/radiance.yaml >/dev/null
  fi
  up; measure $arm
  if [[ $arm == own ]]; then docker exec hyperloom-radiance pkill -9 -f '/opt/radiance/bin/radiance'; docker exec hyperloom-radiance cat /tmp/calib-server-own.log > $O/server-own.log; else docker logs $N > $O/server-stock.log 2>&1; docker rm -f $N >/dev/null; fi
  for i in $(seq 60); do u=$(( $(cat /sys/class/drm/card0/device/mem_info_vram_used) / 1048576 )); (( u < 2000 )) && break; sleep 1; done
done
