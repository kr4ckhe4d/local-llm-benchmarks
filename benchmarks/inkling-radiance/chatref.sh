#!/usr/bin/env bash
# Inkling 2 Mini BF16 chat reference on a Modal H200 (ggml-org/Inkling-2-Mini-GGUF BF16, 48.6 GiB), top-20,
# reasoning_effort 0 (the router preset's default). Fetches chat-ref-bf16.json here and deletes the Volume.
B="$(cd "$(dirname "$0")/.." && pwd)"; O=$B/inkling-radiance
export SCRIPT=modal_chatref.py APP=chatref OUTDIR=$O
F=Inkling-2-Mini-BF16.gguf
ARGS="--repo ggml-org/Inkling-2-Mini-GGUF --file $F --sha 7074c9762e6769a608c7b23960a7fd2444880b1174a3910149749f6d01389aec" \
  CAP=1.50 "$B/run-modal.sh" download > $O/modal-download.log 2>&1
grep -q "DONE download rc=0" $O/modal-download.log || { echo "download failed"; exit 1; }
ARGS="--file $F --label inkling-BF16 --k 20 --kwargs {\"reasoning_effort\":0}" "$B/run-modal.sh" chatref > $O/modal-chatref.log 2>&1
grep -q "DONE chatref rc=0" $O/modal-chatref.log && modal volume get chatref-tmp chat-ref.json $O/chat-ref-bf16.json --force \
  && modal volume get chatref-tmp chat-kld-$F.log $O/modal-llama-server.log --force
[[ -s $O/chat-ref-bf16.json ]] && modal volume delete chatref-tmp --yes
echo "all done"
