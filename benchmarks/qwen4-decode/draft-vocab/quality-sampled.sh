#!/usr/bin/env bash
# code-quality-test.py sampled (Qwen non-thinking settings: temp 0.7, top-p 0.8, top-k 20), seeds 1..8, through the MTP
# server preset with the full draft head and with --spec-draft-vocab 65536. Under sampling, speculative decoding
# keeps the target's distribution whatever the drafter, so the two means should agree within noise.
#   setsid nohup benchmarks/qwen4-decode/draft-vocab/quality-sampled.sh > benchmarks/qwen4-decode/draft-vocab/quality-sampled.log 2>&1 &
set -u
REPO=$HOME/code/local-llm-benchmarks; OUT=$REPO/benchmarks/qwen4-decode/draft-vocab
BIN=${BIN:-$HOME/llama.cpp-q4dec/build/bin}
M=/mnt/fast/models/Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf
PORT=8099; SRV=""; SEEDS=${SEEDS:-"1 2 3 4 5 6 7 8"}
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-server; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
export LD_LIBRARY_PATH=$BIN
for arm in full:0 v64k:65536; do
  name=${arm%%:*}; n=${arm#*:}
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  $BIN/llama-server -m $M --load-mode dio --lazy-mode on -ngl 99 --fit off -c 131072 -fa on -ctk q8_0 -ctv q8_0 \
    -ub 512 -b 2048 -np 1 --spec-type draft-mtp --spec-draft-n-max 2 --spec-draft-vocab $n --port $PORT \
    > $OUT/sampled-server-$name.log 2>&1 & SRV=$!
  for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
  for s in $SEEDS; do
    echo "== $name seed $s $(date -u +%T)"
    python3 $REPO/benchmarks/code-quality-test.py --host http://127.0.0.1:$PORT --label $name-s$s --temperature 0.7 \
      --top-p 0.8 --extra "{\"top_k\": 20, \"min_p\": 0.0, \"seed\": $s}" --save-dir $OUT/sampled-$name-s$s 2>&1 \
      | grep -E "^  [a-z_]+ |checks pass"
  done
  kill $SRV; wait $SRV 2>/dev/null; SRV=""
done
