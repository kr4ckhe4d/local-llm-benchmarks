#!/usr/bin/env bash
# A llama.cpp 4-bit reference at Radiance IQ4R-V4's size: BF16 GGUF from the release (scratch on the NVMe), Q4_K_M from it
# (no imatrix), BF16 GGUF deleted; then its KLD against the Q8_0 reference and its speed on both layouts.
set -u; cd "$(dirname "$0")"; D=$PWD
M=/mnt/fast/models/cascade-3; BF=/mnt/fast/hf-src/cascade-3-bf16.gguf; Q4=$M/Nemotron-Labs-Cascade-3-30B-A3B-Q4_K_M.gguf
echo "== bf16 gguf $(date -u +%T)"
(cd ~/llama.cpp && uv run --no-project --with-requirements requirements/requirements-convert_hf_to_gguf.txt python convert_hf_to_gguf.py \
  /mnt/fast/hf-src/cascade-3 --outtype bf16 --outfile $BF 2>&1 | tail -3)
echo "== quantize $(date -u +%T)"
~/llama.cpp/build/bin/llama-quantize $BF $Q4 Q4_K_M 2>&1 | tail -3
rm -f $BF; ls -la $M
echo "== kld $(date -u +%T)"
( trap '~/code/local-llm-benchmarks/switch-model.sh router nothink >/dev/null 2>&1' EXIT
  ~/code/local-llm-benchmarks/switch-model.sh stop >/dev/null; sleep 3
  K=20 TEMPLATE_KWARGS='{"enable_thinking": false}' MODELS=$M EXTRA="-dev ROCm0,ROCm1 -sm layer" \
    python3 ~/code/local-llm-benchmarks/benchmarks/chat-kld.py run cascade3-q4km $(basename $Q4) $D/run-kld/kld-llama-q4km.json --ref $D/chat-ref-q8-k20.json | tail -1
  python3 ~/code/local-llm-benchmarks/benchmarks/chat-kld.py cmp $D/chat-ref-q8-k20.json $D/run-kld/kld-llama-q4km.json )
OUT=$D/run-speed ARMS="llama-q4 llama-q4-r9700" ./compare.sh
