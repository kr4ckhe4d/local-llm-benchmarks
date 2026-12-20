#!/usr/bin/env bash
# GPTQ calibration Grams for the IQ4R-V4 build: Radiance's --calib-corpus mode on the W4A8 build (+ int8 head),
# R9700 alone, no drafter. Each linear's input Gram (H = sum x x^T) over calib-corpus.jsonl lands in $CD as one
# safetensors file per input; scripts/calib_st2gram.py turns them into the RADGRAM2 files rad-convert reads.
# Host memory is ~1 GB of accumulators a layer (down_proj's input is 19,968 wide), so the 52 layers run in halves.
# Stops the router, restarts it on exit.
set -u
B=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$B/../.." && pwd)
RAD=${RAD:-/mnt/fast/radiance-models/glimmer-uncensored}
CD=${CD:-/mnt/fast/glimmer-unc-calib/st}   # the NVMe: / is a SATA QLC SSD whose writes stall for minutes
mkdir -p "$CD"
cleanup() { docker rm -f radiance-calib >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for half in ${HALVES:-0:26 26:52}; do
  y=$CD/../calib-$half.yaml; y=${y/:/-}
  cat > $y <<YAML
server: {host: 0.0.0.0, port: 8060}
memory: {gpu-headroom-mib: 768}
models:
  glimmer:
    model: /models/glimmer-unc-w4a8.rad
    weight-sidecar: /models/glimmer-unc-w4a8-head-i8.sidecar.rad
    tp: 1
    max-model-len: 16384
    max-num-seqs: 1
    prefix-cache-mib: 0
    num-speculative-tokens: 0
    override-chat-template: /models/muse15-radiance.jinja
    calib-corpus: /corpus/calib-corpus.jsonl
    calib-dir: /calib
    calib-layers: "$half"
YAML
  echo "== layers $half $(date -u +%T)"
  docker run --name radiance-calib --network host --init --ulimit memlock=-1 \
    --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
    --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=1 -v $RAD:/models:ro -v $B:/corpus:ro -v $CD:/calib -v $y:/etc/radiance/radiance.yaml:ro \
    ${IMAGE:-stilldeadcode/radiance:2.9.0} --config /etc/radiance/radiance.yaml 2>&1 | tail -25
  docker rm -f radiance-calib >/dev/null 2>&1
done
ls "$CD" | wc -l; du -sh "$CD"
