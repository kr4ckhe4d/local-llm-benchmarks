#!/usr/bin/env bash
# Bonsai 2.5 (the router's llama.cpp MTP model) on rdna4-mtp-verify: the router's preset (both cards, 128K, q8_0 KV,
# draft-mtp at the default n-max, no mmproj) through three builds/settings, alternating, two rounds:
#   old = the router build (~/llama.cpp), new = rdna4-mtp-verify, v<N> = rdna4-mtp-verify --spec-draft-vocab N (ARMS).
# The first run (broken-rotation/) had a draft head that skipped Bonsai's Hadamard input rotation: 0 drafts accepted.
# llama_bench_match.py (4 prompts x 512, greedy, 2 runs) per arm; then force-check.py on the three arms' answers.
#   setsid nohup benchmarks/qwen4-decode/draft-vocab/bonsai/bonsai.sh > benchmarks/qwen4-decode/draft-vocab/bonsai/bonsai.log 2>&1 &
set -u
REPO=$HOME/code/local-llm-benchmarks; OUT=$REPO/benchmarks/qwen4-decode/draft-vocab/bonsai
OLD=$HOME/llama.cpp/build/bin; NEW=$HOME/llama.cpp-q4dec/build/bin
M=/mnt/fast/models/Ternary-Bonsai-2.5-27B/Ternary-Bonsai-2.5-27B-Q2_0-mtp.gguf
PORT=8099; SRV=""; export PORT
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-server; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
serve() {  # serve <arm> <log> [plain]
  local arm=$1 log=$2 bin=$NEW extra=(--spec-type draft-mtp)
  [[ $arm == old ]] && bin=$OLD
  [[ $arm == v* ]] && extra+=(--spec-draft-vocab ${arm#v})
  [[ ${3:-} == plain ]] && extra=()
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  LD_LIBRARY_PATH=$bin $bin/llama-server -m $M --load-mode dio -ngl 99 -np 1 -c 131072 -ub 512 -b 2048 -fa on \
    -ctk q8_0 -ctv q8_0 "${extra[@]}" --port $PORT > $log 2>&1 & SRV=$!
  for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
}
stop() { kill $SRV; wait $SRV 2>/dev/null; SRV=""; }
for round in 1 2; do
  for arm in ${ARMS:-old new v65536}; do
    serve $arm $OUT/server-$arm-$round.log
    echo "== $arm round $round $(date -u +%T)"
    python3 $REPO/benchmarks/yasakani/llama_bench_match.py --host http://127.0.0.1:$PORT --model bonsai --runs 2 2>&1 | tail -1
    [[ $round == 1 ]] && python3 $OUT/../force-check.py gen $arm $OUT/gen-$arm.json
    stop
  done
done
echo "== force $(date -u +%T)"
serve new $OUT/server-plain.log plain
python3 $OUT/../force-check.py force $OUT/force-report.json $(for a in ${ARMS:-old new v65536}; do echo $OUT/gen-$a.json; done)
stop
