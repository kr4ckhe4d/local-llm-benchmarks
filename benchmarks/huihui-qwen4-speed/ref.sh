#!/bin/bash
# the uncensored model's BF16 reference (modal_ref.py): download, answer, fetch chat-ref-bf16.json into this folder, delete the Volume. About $1 of Modal's monthly free credit
D=$(cd "$(dirname "$0")" && pwd); mkdir -p "$D/ref"; export SCRIPT=$D/modal_ref.py APP=huihui-qwen4-ref OUTDIR=$D/ref
"$D/../run-modal.sh" download > "$D/ref/download.log" 2>&1; grep -q "DONE download rc=0" "$D/ref/download.log" || { echo "download failed"; exit 1; }
CAP=3 "$D/../run-modal.sh" chatref > "$D/ref/chatref.log" 2>&1
grep -q "DONE chatref rc=0" "$D/ref/chatref.log" && modal volume get huihui-qwen4-ref chat-ref-bf16.json "$D/chat-ref-bf16.json" --force
[ -s "$D/chat-ref-bf16.json" ] && modal volume delete huihui-qwen4-ref --yes; echo "all done $(date +%T)"
