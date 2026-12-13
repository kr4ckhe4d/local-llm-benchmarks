#!/usr/bin/env bash
# Math battery (eq4-eval.py: AIME 2025 + MATH-500 level 5, thinking on) per arm and seed.
# Usage: battery.sh "k8 8 0 1" "k16eq4 16 8 1" ...   (name k LLAMA_MOE_NORM_K seed)
# Stops the router; restores it (thinking off) on exit. A rerun resumes unfinished files.
set -u
O=$HOME/code/local-llm-benchmarks/benchmarks/moe-eq4; cd $O
BIN=$HOME/llama.cpp/build-eq4/bin
M=$HOME/photon-work/qwen4/Qwen4-35B-A3B-UD-IQ4_XS.gguf
PORT=8181 NP=${NP:-4} MAXTOK=${MAXTOK:-24576} EFFORT=${EFFORT:-high}
trap 'pkill -f "llama-server.*--port $PORT" ; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $HOME/code/local-llm-benchmarks/switch-model.sh router nothink >/dev/null 2>&1' EXIT
$HOME/code/local-llm-benchmarks/switch-model.sh stop >/dev/null; sleep 3
mkdir -p runs logs
for a in "$@"; do
  read -r name k nk seed <<<"$a"
  out=runs/$name-$EFFORT-s$seed${LIMIT:+-pilot$LIMIT}.jsonl
  env LLAMA_MOE_NORM_K=$nk $BIN/llama-server -m "$M" --load-mode dio --lazy-mode on -ot per_layer_token_embd=CPU \
      -ngl all --fit off -fa on -ctk q8_0 -ctv q8_0 -c $(( NP * (MAXTOK + 1024) )) -np $NP -ub 512 -b 2048 \
      --override-kv qwen4exp.expert_used_count=int:$k --port $PORT > logs/server-$name-s$seed.log 2>&1 &
  until curl -sf -m3 http://127.0.0.1:$PORT/health >/dev/null; do sleep 2; done
  echo "== $name seed $seed $(date -u +%T)"
  uv run --quiet --with math-verify --with pyarrow python -I $O/eq4-eval.py run --label $name --out $out \
      --seed $seed --parallel $NP --max-tokens $MAXTOK --effort $EFFORT --port $PORT --limit ${LIMIT:-0}
  pkill -f "llama-server.*--port $PORT"; sleep 5
done
echo "== all done $(date -u +%T)"
