#!/usr/bin/env bash
# Qwen3.8-27B BF16 chat reference on a Modal H200 (ggml-org/Qwen3.8-27B-GGUF BF16, 50.1 GiB), top-20, thinking off.
# Fetches chat-ref-bf16.json here and deletes the Volume.
B="$(cd "$(dirname "$0")/.." && pwd)"; O=$B/qwen38-27b-radiance
export SCRIPT=modal_chatref.py APP=chatref OUTDIR=$O
F=Qwen3.8-27B-BF16.gguf
ARGS="--repo ggml-org/Qwen3.8-27B-GGUF --file $F --sha 71835b3fc3f4f9cfddb8357919586137802ebf8551451b4487ae34cb8cbf467b" \
  CAP=1.50 "$B/run-modal.sh" download > $O/modal-download.log 2>&1
grep -q "DONE download rc=0" $O/modal-download.log || { echo "download failed"; exit 1; }
ARGS="--file $F --label qwen3.8-27B-BF16 --k 20 --kwargs {\"enable_thinking\":false}" "$B/run-modal.sh" chatref > $O/modal-chatref.log 2>&1
grep -q "DONE chatref rc=0" $O/modal-chatref.log && modal volume get chatref-tmp chat-ref.json $O/chat-ref-bf16.json --force \
  && modal volume get chatref-tmp chat-kld-$F.log $O/modal-llama-server.log --force
[[ -s $O/chat-ref-bf16.json ]] && modal volume delete chatref-tmp --yes
echo "all done"
