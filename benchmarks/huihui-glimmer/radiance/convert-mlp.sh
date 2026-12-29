#!/usr/bin/env bash
# convert-mlp.sh: the third build, the second one with its MLP matrices converted again from calibration recorded on huihui's own model (mlp-grams.py first)
# instead of on AtomicChat's Glimmer. About 45 minutes on both cards; everything else is copied from the second build. NEVER RUN. Needs first: huihui's BF16 GGUF from barracuda in
# /mnt/fast/huihui-glimmer-src, `convert.sh hf`, `ON=own calib.sh` (9 min) and mlp-grams.py.
set -eu
D=$(cd "$(dirname "$0")" && pwd); OLD=$(cd "$D/../../glimmer-uncensored-radiance" && pwd)
SHM=/dev/shm/huihui-glimmer; C=/mnt/fast/huihui-glimmer-calib; HF=/mnt/fast/huihui-glimmer-src/hf; TMP=$HOME/radiance-models/huihui-glimmer-tmp; N=huihui-glimmer-iq4r-v4
curl -sf -m3 http://127.0.0.1:8090/health >/dev/null && { echo "FAILED: the router is up"; exit 1; }
[[ $(ls $C/gram/gram.r0.blk.*.ffn_*.bin | wc -l) == 104 ]] || { echo "FAILED: calibration files missing"; exit 1; }
for l in $(seq 0 51); do for p in gate up down; do echo "model.language_model.layers.$l.mlp.${p}_proj.weight"; done; done > $D/changed-mlp.txt
echo "== mlp $(date +%T)"
docker run --rm --name hh-convert -e ROCR_VISIBLE_DEVICES=0,1 --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
  -v $HF:/src:ro -v $SHM:$SHM:ro -v $HOME/hf-src/glimmer-1.5-assistant:/draft:ro -v $TMP:/out -v /mnt/fast/radiance-models/huihui-glimmer:/have:ro -v $TMP/gram-down:$TMP/gram-down:ro -v $D:/r:ro -v $C/gram:/calib:ro -e CALIB=/calib \
  --entrypoint /opt/radiance/bin/rad-convert stilldeadcode/radiance:2.9.0 /src -o /out/$N-own.rad --recipe /r/museglimmer-30b-iq4r-v4-attn.recipe --reuse /have/$N-attn.rad --changed /r/changed-mlp.txt --draft-model /draft \
  --tokenizer /src/tokenizer.json --chat-template /src/chat_template.jinja --set quantization_config.quant_method=compressed-tensors --gpus 0,1
docker run --rm --user $(id -u):$(id -g) -v $TMP:/m -v $OLD:/r:ro --entrypoint /opt/radiance/bin/rad-sidecar stilldeadcode/radiance:2.13.0 /m/$N-own.rad -o /m/$N-own-fast-heads.sidecar.rad --recipe /r/fast-heads.recipe
echo "== mlp done $(date +%T)"
