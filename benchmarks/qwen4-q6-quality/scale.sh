#!/usr/bin/env bash
# For scale: llama.cpp UD-IQ4_XS scored like run.sh's two ~6-bit files. Stops the router, restarts it after.
set -u
B=$HOME/code/local-llm-benchmarks/benchmarks; cd $B/qwen4-q6-quality; Q=Qwen4-35B-A3B
export K=20 EXTRA="--lazy-mode on -ot per_layer_token_embd=CPU --fit off"
trap '$HOME/code/local-llm-benchmarks/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$HOME/code/local-llm-benchmarks/switch-model.sh stop >/dev/null; sleep 3
f=$(ls /mnt/fast/models/$Q/UD-IQ4_XS/ | grep -- -00001-of- )
python3 $B/chat-kld.py run llama-ud-iq4_xs $Q/UD-IQ4_XS/$f llama-ud-iq4_xs.json --ref ref-q8_0.json | tail -1
python3 $B/chat-kld.py cmp ref-q8_0.json llama-ud-iq4_xs.json
