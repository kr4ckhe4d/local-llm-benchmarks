#!/usr/bin/env bash
# force-check.py over three servers (no drafter, MTP full draft head, MTP 64K draft head), then one plain server
# forcing all three answer sets. MTP server preset otherwise (both cards, 128K, q8_0 KV). Usage:
#   setsid nohup benchmarks/qwen4-decode/draft-vocab/force-check.sh > benchmarks/qwen4-decode/draft-vocab/force-check.log 2>&1 &
# DRAFT_VOCAB_ARG: how the 64K arm is set (the env var of 9fb4a8731, or --spec-draft-vocab 65536 for the option build).
set -u
REPO=$HOME/code/local-llm-benchmarks; OUT=$REPO/benchmarks/qwen4-decode/draft-vocab
BIN=${BIN:-$HOME/llama.cpp-q4dec/build/bin}
M=/mnt/fast/models/Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf
PORT=8099; SRV=""; export PORT
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-server; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
export LD_LIBRARY_PATH=$BIN
serve() {  # serve <log> <env...> -- <args...>
  local log=$1; shift
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  env "$@" $BIN/llama-server -m $M --load-mode dio --lazy-mode on -ngl 99 --fit off -c 131072 -fa on \
    -ctk q8_0 -ctv q8_0 -ub 512 -b 2048 -np 1 --port $PORT "${EXTRA_ARGS[@]}" > $log 2>&1 & SRV=$!
  for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
}
stop() { kill $SRV; wait $SRV 2>/dev/null; SRV=""; }
MTP=(--spec-type draft-mtp --spec-draft-n-max 2)
read -r -a V64 <<< "${DRAFT_VOCAB_ARG:-LLAMA_MTP_DRAFT_VOCAB=65536}"
for arm in nodraft full v64k; do
  echo "== gen $arm $(date -u +%T)"
  case $arm in
    nodraft) EXTRA_ARGS=(); serve $OUT/force-server-$arm.log X=0 ;;
    full)    EXTRA_ARGS=("${MTP[@]}"); serve $OUT/force-server-$arm.log X=0 ;;
    v64k)    if [[ ${V64[0]} == --* ]]; then EXTRA_ARGS=("${MTP[@]}" "${V64[@]}"); serve $OUT/force-server-$arm.log X=0
             else EXTRA_ARGS=("${MTP[@]}"); serve $OUT/force-server-$arm.log "${V64[@]}"; fi ;;
  esac
  python3 $OUT/force-check.py gen $arm $OUT/gen-$arm.json
  stop
done
echo "== force $(date -u +%T)"
EXTRA_ARGS=(); serve $OUT/force-server-plain.log X=0
python3 $OUT/force-check.py force $OUT/force-report.json $OUT/gen-nodraft.json $OUT/gen-full.json $OUT/gen-v64k.json
stop
