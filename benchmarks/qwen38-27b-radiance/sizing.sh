#!/usr/bin/env bash
# How much context the R9700 alone holds for the IQ8R (int8 KV, drafter on): start, read the KV report, stop.
# Usage: sizing.sh SEQS HEADROOM_MIB [CTX]. Stops the router, restarts it on exit.
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen38-27b-radiance/sizing; S=$1; H=$2; C=${3:-131072}
trap 'docker rm -f radiance-size >/dev/null 2>&1; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
y=$D/s$S-h$H.yaml; cat > $y <<YAML
server: {host: 0.0.0.0, port: 8060}
memory: {gpu-headroom-mib: $H}
models:
  qwen38-27b:
    model: /models/qwen3.8-27b-iq8r-dflash.rad
    tp: 1
    max-model-len: $C
    max-num-seqs: $S
    prefix-cache-mib: 0
    vision-tower-placement: ram
    kv-cache-dtype: i8
YAML
docker run -d --name radiance-size --network host --init --ulimit memlock=-1 --device /dev/kfd --device /dev/dri \
  --security-opt seccomp=unconfined --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
  -e ROCR_VISIBLE_DEVICES=1 -v $HOME/radiance-models/qwen38-27b:/models:ro -v $y:/etc/radiance/radiance.yaml:ro stilldeadcode/radiance:latest \
  --config /etc/radiance/radiance.yaml >/dev/null
for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:8060/health >/dev/null && break; docker ps -q -f name=radiance-size | grep -q . || break; sleep 1; done
docker logs radiance-size > $D/s$S-h$H.log 2>&1
echo "seqs $S headroom $H: $(grep -E '^\s+kv_(attn|gdn_state|draft)' $D/s$S-h$H.log | awk '{print $1, $(NF-1), $NF}' | tr '\n' ' ')"
grep -E 'holds .* tokens but|STOPPED|^E ' $D/s$S-h$H.log | head -2 | cut -c1-160
