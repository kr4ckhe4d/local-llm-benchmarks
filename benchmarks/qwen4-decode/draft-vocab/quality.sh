#!/usr/bin/env bash
# Quality of the reduced MTP draft head: code-quality-test.py (model-written code run against hidden checks, scored
# per check) through the MTP server preset (both cards, 128K, q8_0 KV), thinking off (greedy thinking loops to the token cap on this model), greedy. Arms: no drafter
# (how far batch-shape flips alone move the score), full draft head, LLAMA_MTP_DRAFT_VOCAB=65536.
#   setsid nohup benchmarks/qwen4-decode/draft-vocab/quality.sh > benchmarks/qwen4-decode/draft-vocab/quality.log 2>&1 &
set -u
REPO=$HOME/code/local-llm-benchmarks; OUT=$REPO/benchmarks/qwen4-decode/draft-vocab
BIN=${BIN:-$HOME/llama.cpp-q4dec/build/bin}
M=/mnt/fast/models/Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf
PORT=8099; SRV=""
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-server; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
export LD_LIBRARY_PATH=$BIN
for arm in nodraft:0 full:0 v64k:65536; do
  name=${arm%%:*}; n=${arm#*:}
  spec=(--spec-type draft-mtp --spec-draft-n-max 2); [[ $name == nodraft ]] && spec=()
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  LLAMA_MTP_DRAFT_VOCAB=$n $BIN/llama-server -m $M --load-mode dio --lazy-mode on -ngl 99 --fit off -c 131072 -fa on \
    -ctk q8_0 -ctv q8_0 -ub 512 -b 2048 -np 1 "${spec[@]}" --port $PORT > $OUT/quality-server-$name.log 2>&1 & SRV=$!
  for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
  for think in off; do
    t=(); [[ $think == on ]] && t=(--thinking)
    echo "== $name thinking $think $(date -u +%T)"
    python3 $REPO/benchmarks/code-quality-test.py --host http://127.0.0.1:$PORT --label $name-think-$think "${t[@]}" \
      --save-dir $OUT/quality-$name-think-$think 2>&1 | tail -12
  done
  kill $SRV; wait $SRV 2>/dev/null; SRV=""
done
