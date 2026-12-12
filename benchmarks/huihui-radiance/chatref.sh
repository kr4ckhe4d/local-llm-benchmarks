#!/usr/bin/env bash
# BF16 chat references for the two huihui models on a Modal H200, as ../qwen38-27b-radiance/chatref.sh and
# ../inkling-radiance/chatref.sh made them for the stock models (top-20, the presets' default thinking setting).
#   ./chatref.sh q38      huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF bf16 (50.9 GiB), thinking off
#   ./chatref.sh inkling  huihui-ai/Huihui-Inkling-2-Mini-abliterated-GGUF ggml-org BF16 (48.6 GiB), reasoning_effort 0
# Writes chat-ref-bf16-<which>.json here and deletes the Volume.
B="$(cd "$(dirname "$0")/.." && pwd)"; O=$B/huihui-radiance; W=$1
export SCRIPT=modal_chatref.py APP=chatref OUTDIR=$O
case $W in
q38) R=huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF; P=Huihui-Qwen3.8-27B-abliterated-bf16.gguf
     SHA=b880f2042df16a9a493800c83f1ee16b7cd46e8ca695f193655940a1949e9097; KW='{"enable_thinking":false}' ;;
inkling) R=huihui-ai/Huihui-Inkling-2-Mini-abliterated-GGUF; P=ggml-org/Huihui-Inkling-2-Mini-abliterated-BF16.gguf
     SHA=c1c0c021728b1ec839d40fdbd397216da112c6d29caa57479d371cbebbda7b3d; KW='{"reasoning_effort":0}' ;;
*) echo "usage: $0 q38|inkling"; exit 2 ;;
esac
F=$(basename $P)
ARGS="--repo $R --file $P --sha $SHA" CAP=1.50 "$B/run-modal.sh" download > $O/modal-download-$W.log 2>&1
grep -q "DONE download rc=0" $O/modal-download-$W.log || { echo "download failed"; exit 1; }
ARGS="--file $P --label huihui-$W-BF16 --k 20 --kwargs $KW" "$B/run-modal.sh" chatref > $O/modal-chatref-$W.log 2>&1
grep -q "DONE chatref rc=0" $O/modal-chatref-$W.log && modal volume get chatref-tmp chat-ref.json $O/chat-ref-bf16-$W.json --force \
  && modal volume get chatref-tmp chat-kld-$F.log $O/modal-llama-server-$W.log --force
[[ -s $O/chat-ref-bf16-$W.json ]] && modal volume delete chatref-tmp --yes
echo "all done $W"
