#!/usr/bin/env bash
# longkld.py through llama-server arms (both cards, f16 KV, no drafter): name:ENV[:ub[:extra]] (ENV may be empty, ub
# defaults to 1024, extra = server flags with commas for spaces, e.g. -fa,off)
#   ARMS="dense:GGML_CUDA_RDNA4_OFF=fa_sparse sparse: dense512:GGML_CUDA_RDNA4_OFF=fa_sparse:512" longkld.sh
# (builds before the switches were merged: GGML_CUDA_FA_SPARSE_RDNA=0)
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode
BIN=${BIN:-$HOME/llama.cpp-q4dec/build/bin}
M=$HOME/llama.cpp/models/Qwen4-35B-A3B/UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf
PORT=8099; SRV=""
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -f "$BIN/llama-server"; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for arm in ${ARMS:-dense:GGML_CUDA_RDNA4_OFF=fa_sparse sparse:}; do
  IFS=: read -r name aenv ub extra <<< "$arm"
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  env ${aenv:-_X=0} LD_LIBRARY_PATH=$BIN $BIN/llama-server -m $M --load-mode dio --lazy-mode on -ot per_layer_token_embd=CPU \
    -ngl 99 --fit off -c ${CTX:-81920} -fa on ${extra//,/ } -ctk f16 -ctv f16 -ub ${ub:-1024} -b 2048 -np 1 --port $PORT > $D/longkld-server-$name.log 2>&1 & SRV=$!
  for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
  echo "== $name ${aenv:-} -ub ${ub:-1024} ${extra//,/ }"
  python3 $D/longkld.py run --host http://127.0.0.1:$PORT --out $D/longkld-$name.json ${LK_ARGS:-}
  kill $SRV; wait $SRV 2>/dev/null; SRV=""
done
