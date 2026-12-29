#!/usr/bin/env bash
# huihui's abliterated Muse Glimmer 1.5 (BF16 GGUF) to a Radiance IQ4R-V4 .rad, by the recipe of the router's Glimmer. Steps, each skipped when its result is there:
#   hf      GGUF -> HF BF16 checkpoint (gguf2hf.py), partly in RAM, since it and the Grams do not fit the NVMe together
#   grams   calib.sh's safetensors -> RADGRAM2, named as rad-convert looks them up
#   rad     GPTQ on both cards (about an hour), written to / and moved to the NVMe afterwards
#   heads   the sidecar with both output layers (int8, 2-bit draft copy), as the router's Glimmer
#   attn    the second build: attention calibrated too, on huihui's own first build (ON=own calib.sh, attn-grams.sh); the rest copied from the first
# Usage: convert.sh hf|grams|rad|heads|attn
set -eu
D=$(cd "$(dirname "$0")" && pwd); OLD=$(cd "$D/../../glimmer-uncensored-radiance" && pwd)
SHM=/dev/shm/huihui-glimmer; C=/mnt/fast/huihui-glimmer-calib; GG=/mnt/fast/huihui-glimmer-src/Huihui-Muse-Glimmer-1.5-30B-abliterated-BF16.gguf; HF=/mnt/fast/huihui-glimmer-src/hf
TMP=$HOME/radiance-models/huihui-glimmer-tmp; OUT=/mnt/fast/radiance-models/huihui-glimmer; N=huihui-glimmer-iq4r-v4
gpu=(-e ROCR_VISIBLE_DEVICES=0,1 --device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)")
echo "== $1 $(date +%T)"
case $1 in
  hf) mkdir -p $HF $SHM   # 12 of the 17 shards go to RAM through links (a user may hold 49 GiB there), the rest to the NVMe
      for i in $(seq 12); do f=$(printf 'model-%05d-of-00017.safetensors' $i); ln -sfn $SHM/$f $HF/$f; done
      PYTHONPATH=$HOME/llama.cpp/gguf-py python3 $OLD/gguf2hf.py $GG $HOME/hf-src/glimmer-1.5-meta $HF
      [[ $(ls -L $HF/*.safetensors | wc -l) == 17 ]] || exit 1
      rm $GG; ls -laL $HF ;;
  grams) python3 - $C/st <<'P'
import json, os, struct, sys
d = sys.argv[1]
for f in sorted(os.listdir(d)):   # the recipe reads MLP Grams only
    with open(f"{d}/{f}", "rb") as h: meta = json.loads(h.read(struct.unpack("<Q", h.read(8))[0]))["__metadata__"]
    if ".mlp." not in meta["linears"]: os.remove(f"{d}/{f}"); print("not needed:", f)
P
      python3 $OLD/tools/calib_st2gram.py $C/st $C/gram --delete-src; ls $C/gram | head -4
      for l in $(seq 0 51); do
        for p in gate_proj:ffn_gate_up down_proj:ffn_down; do
          s=$(ls $C/gram/gram.r0.*layers.$l.mlp.${p%:*}*.bin); ln -f "$s" $C/gram/gram.r0.blk.$l.${p#*:}.bin; done; done
      ls $C/gram/gram.r0.blk.*.bin | wc -l ;;
  rad) curl -sf -m3 http://127.0.0.1:8090/health >/dev/null && { echo "FAILED: the router is up"; exit 1; }
      mkdir -p $TMP; docker run --rm --name hh-convert -v $HF:/src:ro -v $SHM:$SHM:ro -v $HOME/hf-src/glimmer-1.5-assistant:/draft:ro -v $TMP:/out -v $OLD:/r:ro -v $C/gram:/calib:ro -e CALIB=/calib "${gpu[@]}" \
        --entrypoint /opt/radiance/bin/rad-convert stilldeadcode/radiance:2.9.0 /src -o /out/$N.rad --recipe /r/museglimmer-30b-iq4r-v4.recipe --draft-model /draft \
        --tokenizer /src/tokenizer.json --chat-template /src/chat_template.jinja --set quantization_config.quant_method=compressed-tensors --gpus 0,1 ;;
  attn) curl -sf -m3 http://127.0.0.1:8090/health >/dev/null && { echo "FAILED: the router is up"; exit 1; }
      [[ $(ls $C/gram-attn/gram.r0.blk.*.attn_*.bin | wc -l) == 260 ]] || { echo "FAILED: calibration files missing"; exit 1; }
      docker run --rm --name hh-convert -v $HF:/src:ro -v $SHM:$SHM:ro -v $HOME/hf-src/glimmer-1.5-assistant:/draft:ro -v $TMP:/out -v $D:/r:ro -v $OUT:/first:ro -v $C/gram-attn:/calib:ro -e CALIB=/calib "${gpu[@]}" \
        --entrypoint /opt/radiance/bin/rad-convert stilldeadcode/radiance:2.9.0 /src -o /out/$N-attn.rad --recipe /r/museglimmer-30b-iq4r-v4-attn.recipe --reuse /first/$N.rad --draft-model /draft \
        --tokenizer /src/tokenizer.json --chat-template /src/chat_template.jinja --set quantization_config.quant_method=compressed-tensors --gpus 0,1
      docker run --rm --user $(id -u):$(id -g) -v $TMP:/m -v $OLD:/r:ro --entrypoint /opt/radiance/bin/rad-sidecar stilldeadcode/radiance:2.13.0 /m/$N-attn.rad -o /m/$N-attn-fast-heads.sidecar.rad --recipe /r/fast-heads.recipe
      ls -la $TMP ;;
  heads) mkdir -p $OUT; [[ -s $TMP/$N.rad && ! -e $TMP/$N.rad.journal ]] && rm -rf $C/gram $C/st   # 86 GiB: the model does not fit beside them
      [[ -f $TMP/$N.rad && ! -f $OUT/$N.rad ]] && { s=$(sha256sum < $TMP/$N.rad); cp $TMP/$N.rad $OUT/; [[ $s == "$(sha256sum < $OUT/$N.rad)" ]]; }
      cp /mnt/fast/radiance-models/glimmer-uncensored/muse15-radiance.jinja $OUT/
      docker run --rm --user $(id -u):$(id -g) -v $OUT:/m -v $OLD:/r:ro --entrypoint /opt/radiance/bin/rad-sidecar stilldeadcode/radiance:2.13.0 /m/$N.rad -o /m/$N-fast-heads.sidecar.rad --recipe /r/fast-heads.recipe
      ls -la $OUT ;;
esac
echo "== $1 done $(date +%T)"
