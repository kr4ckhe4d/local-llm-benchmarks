#!/usr/bin/env bash
# Decode and prefill at context depth, router build vs qwen4-decode build, with the daily 128K preset's flags (both
# cards, MTP n-max 2, f16 KV, -ub 1024, mmproj loaded): throughput-test.py, n=2 per depth, 700 tokens, greedy.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode
MD=$HOME/llama.cpp/models/Qwen4-35B-A3B
M=$MD/UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf
PORT=8099; SRV=""
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; [[ -n $SRV ]] && kill -9 $SRV; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for arm in ${ARMS:-router:$HOME/llama.cpp/build/bin qwen4-decode:$HOME/llama.cpp-q4dec/build/bin}; do
  IFS=: read -r name bin aenv <<< "$arm"
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  env ${aenv:-_X=0} LD_LIBRARY_PATH=$bin $bin/llama-server -m $M --mmproj $MD/mmproj-BF16.gguf --load-mode dio --lazy-mode on \
    -ot per_layer_token_embd=CPU -ngl 99 --fit off -c 131072 -fa on -ctk f16 -ctv f16 -ub 1024 -b 2048 -np 1 \
    --spec-type draft-mtp --spec-draft-n-max 2 --port $PORT > $D/depth-server-$name.log 2>&1 & SRV=$!
  for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
  echo "== $name ${aenv:-} $(cd $bin/../.. && git log -1 --format='%h %s' | cut -c1-80)"
  for d in ${DEPTHS:-0 16384 32768 65536 116000}; do
    echo "## depth $d"
    python3 $REPO/benchmarks/throughput-test.py --host http://127.0.0.1:$PORT --runs 2 --depth $d --json $D/depth-$name.jsonl 2>&1 | grep -E "^(run|prompt|tg|draft)"
  done
  kill $SRV; wait $SRV 2>/dev/null; SRV=""
done
