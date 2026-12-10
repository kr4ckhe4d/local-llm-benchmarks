#!/usr/bin/env bash
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/radiance-iq8r; Y=$1; N=radiance-repro
trap 'docker rm -f $N >/dev/null 2>&1; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
docker run -d --name $N --network host --init --ulimit memlock=-1 --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined ${DOCKER_ENV:-} \
  --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" -e ROCR_VISIBLE_DEVICES=${GPUS:-0,1} \
  -v $HOME/radiance-models:$HOME/radiance-models -v /mnt/fast/radiance-ngram:/mnt/fast/radiance-ngram -v $Y:/etc/radiance/radiance.yaml:ro \
  ${IMAGE:-stilldeadcode/radiance:latest} --config /etc/radiance/radiance.yaml >/dev/null
for i in $(seq 300); do docker ps -q -f name=$N | grep -q . || { docker logs $N 2>&1 | grep -E "^(E|W one)" | head -5; break; }; curl -sf -m2 http://127.0.0.1:8060/v1/models >/dev/null && break; sleep 1; done
python3 $D/${SCRIPT:-repro.py} $REPO/benchmarks/qwen4-q6-quality/chat-ref-bf16.json ${OUTJ:-}
[ -n "${KEEPLOG:-}" ] && docker logs $N > $KEEPLOG 2>&1
