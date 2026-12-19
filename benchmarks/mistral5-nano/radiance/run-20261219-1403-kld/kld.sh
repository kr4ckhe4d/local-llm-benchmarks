#!/bin/bash
B=~/code/local-llm-benchmarks/benchmarks; REPO=~/code/local-llm-benchmarks
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
echo "== reference: llama.cpp UD-Q8_K_XL (fit, 8K) $(date -u +%T)"
MODELS=/mnt/fast/models FLAGS="-np 1 -c 8192 -fa on -ub 2048 -b 2048" K=20 python3 $B/chat-kld.py run q8-ref mistral5-nano/UD-Q8_K_XL/NemoChonk-Nano-95B-A7B-Preview-UD-Q8_K_XL-00001-of-00002.gguf /home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/run-20261219-1403-kld/ref-q8.json 2>&1 | tail -3
ARMS="even - no
even-repeat - no
uneven-160-352 160,352 yes" POOL=49152 MTP=0 REF=/home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/run-20261219-1403-kld/ref-q8.json HOOK=/home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/kld-hook.sh OUT=/home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/run-20261219-1403-kld/arms /home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/split-test.sh
echo "== uneven against even (same engine)"; python3 $B/chat-kld.py cmp /home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/run-20261219-1403-kld/arms/kld-even.json /home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/run-20261219-1403-kld/arms/kld-uneven-160-352.json
echo "== even against even-repeat (noise floor)"; python3 $B/chat-kld.py cmp /home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/run-20261219-1403-kld/arms/kld-even.json /home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/run-20261219-1403-kld/arms/kld-even-repeat.json
echo "== all done"
