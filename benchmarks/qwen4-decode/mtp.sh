#!/usr/bin/env bash
# Router-preset speed (both cards, MTP n-max 2, f16 KV, 128K) of the router build vs the qwen4-decode build, alternating,
# with llama_bench_match.py (4 prompts x 512 tokens, greedy unless BENCH_ARGS="--temp 1.0", thinking off, RUNS runs, default 2).
# MODEL=<gguf> replaces the Q6 file.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode
M=${MODEL:-$HOME/llama.cpp/models/Qwen4-35B-A3B/UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf}
PORT=8099; SRV=""
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; [[ -n $SRV ]] && kill -9 $SRV; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for arm in ${ARMS:-base:$HOME/llama.cpp/build/bin new:$HOME/llama.cpp-q4dec/build/bin base:$HOME/llama.cpp/build/bin new:$HOME/llama.cpp-q4dec/build/bin}; do
  # arm = name:bindir[:ENV=VALUE[:n-max]] (ENV may be empty; n-max defaults to 2)
  IFS=: read -r name bin aenv nmax <<< "$arm"
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  env ${aenv:-_X=0} LD_LIBRARY_PATH=$bin $bin/llama-server -m $M --load-mode dio --lazy-mode on -ot per_layer_token_embd=CPU -ngl 99 --fit off -c 131072 -fa on \
    -ctk f16 -ctv f16 -ub 1024 -b 2048 -np 1 --spec-type draft-mtp --spec-draft-n-max ${nmax:-2} --port $PORT > $D/mtp-server-$name.log 2>&1 & SRV=$!
  for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
  echo "== $name ${aenv:-} n-max ${nmax:-2}"
  python3 $REPO/benchmarks/yasakani/llama_bench_match.py --host http://127.0.0.1:$PORT --model qwen4 --runs ${RUNS:-2} ${BENCH_ARGS:-} 2>&1 | tail -2
  kill $SRV; wait $SRV 2>/dev/null; SRV=""
done
