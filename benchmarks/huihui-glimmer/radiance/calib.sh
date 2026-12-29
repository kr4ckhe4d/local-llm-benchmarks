#!/usr/bin/env bash
# GPTQ calibration for huihui's Glimmer: the MLP input Grams, as ../../glimmer-uncensored-radiance/calib.sh, but recorded on the router's Glimmer
# (AtomicChat's abliterated build, IQ4R-V4 with the int8 head, KLD 0.025 on one card), a close relative of huihui's model, instead of on a rough
# W4A8 build of the model itself (KLD 0.111) that would have to be made first. R9700 alone, no drafter, the same 42,914 chat tokens.
# Writes safetensors to $CD. Does not touch the router: refuses to run while it is up. AtomicChat's build left this PC on 2026-12-30: fetch it from barracuda
# (llm-models/muse-glimmer/Muse-Glimmer-1.5-30B-Uncensored-radiance-iq4r) to run the first kind again.
set -u
OLD=$(cd "$(dirname "$0")/../../glimmer-uncensored-radiance" && pwd); CD=${CD:-/mnt/fast/huihui-glimmer-calib/st}
# ON=own: the second time (2026-12-30), on huihui's model itself, its output layer at BF16. Then that was the first IQ4R-V4 build, since deleted; now it takes the one in use
if [[ ${ON:-atomicchat} == own ]]; then RAD=/mnt/fast/radiance-models/huihui-glimmer; M=huihui-glimmer-iq4r-v4-attn.rad; SIDE=""
else RAD=/mnt/fast/radiance-models/glimmer-uncensored; M=glimmer-unc-iq4r-v4.rad; SIDE="    weight-sidecar: /models/glimmer-unc-iq4r-v4-head-i8.sidecar.rad"; fi
curl -sf -m3 http://127.0.0.1:8090/health >/dev/null && { echo "FAILED: the router is up"; exit 1; }
mkdir -p "$CD"
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 4194304 )) && { echo "MemAvailable ${a} kB, stopping"; docker kill hh-calib; }; done ) >&2 2>/dev/null & W=$!
trap 'kill $W; docker rm -f hh-calib >/dev/null 2>&1' EXIT
for half in ${HALVES:-0:26 26:52}; do
  y=$CD/../calib-${half/:/-}.yaml
  cat > "$y" <<YAML
server: {host: 127.0.0.1, port: 8061}
memory: {gpu-headroom-mib: 768}
models:
  glimmer:
    model: /models/$M
$SIDE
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
  echo "== layers $half $(date +%T)"
  docker run --name hh-calib --network host --init --ulimit memlock=-1 --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined \
    --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" -e ROCR_VISIBLE_DEVICES=1 \
    -v $RAD:/models:ro -v $OLD:/corpus:ro -v $CD:/calib -v $y:/etc/radiance/radiance.yaml:ro stilldeadcode/radiance:2.9.0 --config /etc/radiance/radiance.yaml > "$CD/../calib-${half/:/-}.log" 2>&1
  grep -E 'calib|^E|rror' "$CD/../calib-${half/:/-}.log" | tail -5; docker rm -f hh-calib >/dev/null 2>&1
done
ls "$CD" | wc -l; du -sh "$CD"; echo "== done $(date +%T)"
