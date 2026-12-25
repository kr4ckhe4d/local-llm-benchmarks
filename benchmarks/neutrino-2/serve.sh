#!/usr/bin/env bash
# serve.sh CARD PORT [llama-server arguments]: Neutrino-2 with its draft head on one card (0 = RX 9070 XT, 1 = R9700); BUILD names the llama.cpp build folder, DRAFT=0 leaves the draft head out,
# MD, SPEC and CTX change the draft model, the kinds of guesses and the context, GUESSES=greedy takes the head's first choice instead of drawing one. Runs in the foreground.
# Thinking stops at 4,096 tokens a reply, the makers' limit for effort medium (12,288 for high), with their closing line: without it the model mostly starts the same thought again.
set -u
N=${NEUTRINO:-/mnt/fast/neutrino2}; card=$1 port=$2; shift 2; B=${BUILD:-$N/port/llama.cpp/build}
# the token embeddings on the card too, so that the tokens of a draft can stay there (EMBD=cpu: in RAM, as the port does)
d=(-md "${MD:-$N/gguf/neutrino-2-draft.gguf}" -ngld 99 --spec-type "${SPEC:-draft-dspark}" --spec-draft-sampling "${GUESSES:-probabilistic}" --spec-draft-n-max "${DRAFT:-2}" --spec-draft-n-ubatch 128); [ "${DRAFT:-2}" = 0 ] && d=()
[ "${DRAFT:-2}" != 0 ] && [ "${EMBD:-card}" = card ] && d+=(-ot "token_embd.weight=Vulkan0")
export GGML_VK_VISIBLE_DEVICES=$card LD_LIBRARY_PATH=$B/bin
exec "$B/bin/llama-server" -m "${GGUF:-$N/gguf/neutrino-2-packed.gguf}" -ngl 99 -c "${CTX:-65536}" -np 1 --temp 0.6 --top-p 0.95 --reasoning-budget 4096 --reasoning-budget-message $'\n\nTime to summarize and give the final answer.' "${d[@]}" --host 127.0.0.1 --port "$port" --no-webui "$@"
