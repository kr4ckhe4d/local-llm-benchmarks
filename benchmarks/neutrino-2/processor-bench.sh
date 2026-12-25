#!/usr/bin/env bash
# processor-bench.sh PUBLISHED NOW AVX2: Neutrino-2 on the processor alone, without guesses, 8 threads: llama-bench of the port as published, of the version here and of the same without AVX-512.
# Prints processor-bench.txt
set -u; N=${NEUTRINO:-/mnt/fast/neutrino2}; export GGML_VK_VISIBLE_DEVICES=
b() { LD_LIBRARY_PATH=$(dirname "$2") "$2" -m $N/gguf/neutrino-2-packed.gguf -ngl 0 -dev none -t 8 -p $3 -n $4 -r $5 $([ $5 = 1 ] && echo --no-warmup) -o jsonl 2> /dev/null | python3 -c "
import json, sys
for l in sys.stdin: x = json.loads(l); print(f\"$1: {'reads' if x['n_prompt'] else 'writes'} {x['avg_ts']:.2f} tok/s ({x['n_prompt'] or x['n_gen']} tokens, $5 runs, +-{x['stddev_ts']:.2f})\")"; }
b "as published" "$1" 512 8 1; b "now, AVX-512" "$2" 512 64 3; b "now, AVX2" "$3" 512 64 3
