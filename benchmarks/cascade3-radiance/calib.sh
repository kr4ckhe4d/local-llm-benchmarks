#!/usr/bin/env bash
# GPTQ calibration Grams for Cascade 3's IQ4R-V4 build: Radiance's calib-corpus mode on the W4C build (plain int4 RTN
# experts), R9700 alone, stilldeadcode/radiance:2.11.0 with the cascade3-nemotronh plugin. Each linear's input Gram
# (H = sum x x^T) over calib-corpus.jsonl (no_robots, Cascade's template, ~100K tokens) lands in $CD as safetensors;
# ../glimmer-uncensored-radiance/tools/calib_st2gram.py turns them into the RADGRAM2 files rad-convert reads.
# Per-expert down Grams are 128 x 1920^2 f32 a layer (1.9 GB), so the 52 layers run in halves. Stops the router,
# restarts it on exit. nemotronh reads the older protocol: RADIANCE_CALIB_DIR / _LAYERS (lo-hi, inclusive) / _TOKENS
# (writes once it has seen that many rows), RADGRAM2 files straight into $CD; calib-corpus only drives the documents.
set -u
B=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$B/../.." && pwd)
RAD=${RAD:-/mnt/fast/radiance-models/cascade-3}; HOMEP=${HOMEP:-/mnt/fast/cascade3-build/home}
CD=${CD:-/mnt/fast/cascade3-calib/st}; mkdir -p "$CD"
cleanup() { docker rm -f radiance-calib >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for half in ${HALVES:-0:26 26:52}; do
  lo=${half%:*}; hi=${half#*:}
  y=$CD/../calib-$half.yaml; y=${y/:/-}
  cat > $y <<YAML
server: {host: 0.0.0.0, port: 8060}
memory: {gpu-headroom-mib: 768}
models:
  cascade:
    model: /models/${CALIB_RAD:-cascade3-w4c.rad}
    tp: 1
    max-model-len: 16384
    max-num-seqs: 1
    prefix-cache-mib: 0
    calib-corpus: /corpus/calib-corpus.jsonl
    calib-dir: /calib
    calib-layers: "$half"
YAML
  echo "== layers $half $(date -u +%T)"
  docker run --name radiance-calib --network host --init --ulimit memlock=-1 \
    --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
    --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=1 -e RADIANCE_HOME=/plugins:/opt/radiance/share/radiance \
    -e RADIANCE_CALIB_DIR=/calib -e RADIANCE_CALIB_LAYERS=$lo-$((hi-1)) -e RADIANCE_CALIB_TOKENS=${CALIB_TOKENS:-90000} \
    -v $RAD:/models:ro -v $HOMEP:/plugins:ro -v $B:/corpus:ro -v $CD:/calib -v $y:/etc/radiance/radiance.yaml:ro \
    ${IMAGE:-stilldeadcode/radiance:2.11.0} --config /etc/radiance/radiance.yaml > ${y%.yaml}.log 2>&1; grep -E "calib|^E|radiance: " ${y%.yaml}.log | tail -12
  docker rm -f radiance-calib >/dev/null 2>&1
done
ls "$CD" | wc -l; du -sh "$CD"
