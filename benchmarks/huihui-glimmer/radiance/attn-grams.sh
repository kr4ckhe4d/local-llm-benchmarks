#!/usr/bin/env bash
# attn-grams.sh LAYERS...: calib.sh's recordings of the attention inputs -> RADGRAM2 under the names rad-convert looks up (the MLP's stay as they are)
set -eu
D=$(cd "$(dirname "$0")" && pwd); C=/mnt/fast/huihui-glimmer-calib; P=model.language_model.layers; mkdir -p $C/gram-attn
T=$(mktemp -d $C/links.XXXX); trap 'rm -rf $T' EXIT
for l in "$@"; do ln -s $C/st/$P.$l.input.safetensors $C/st/$P.$l.self_attn.o_proj.input.safetensors $T/; done
python3 $D/../../glimmer-uncensored-radiance/tools/calib_st2gram.py $T $C/gram-attn | tail -1
for l in "$@"; do
  for p in q_proj:attn_q k_proj:attn_k v_proj:attn_v gate_proj:attn_gate o_proj:attn_output; do mv $C/gram-attn/gram.r0.$P.$l.self_attn.${p%:*}.bin $C/gram-attn/gram.r0.blk.$l.${p#*:}.bin; done; done
ls $C/gram-attn | wc -l; du -sh $C/gram-attn | cut -f1
