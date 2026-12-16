#!/usr/bin/env bash
# MTP drafts over a prefix of the vocabulary (--spec-draft-vocab N, 0 = full head; the first screen, 9fb4a8731, used
# the env var LLAMA_MTP_DRAFT_VOCAB=N): huihui Qwen3.8 UD-Q6_K_XL, the
# MTP server preset (both cards, 128K, q8_0 KV, n-max 2), llama_bench_match.py (4 prompts x 512, 2 runs) and the greedy
# text of the 4 bench prompts, which must match the full-head arm.
#   setsid nohup benchmarks/qwen4-decode/draft-vocab/screen.sh 0 32768 ... > benchmarks/qwen4-decode/draft-vocab/screen.log 2>&1 &
set -u
REPO=$HOME/code/local-llm-benchmarks; OUT=$REPO/benchmarks/qwen4-decode/draft-vocab
BIN=${BIN:-$HOME/llama.cpp-q4dec/build/bin}
M=/mnt/fast/models/Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf
PORT=8099; SRV=""
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-server; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
export LD_LIBRARY_PATH=$BIN
k=0
for n in "$@"; do
  k=$((k+1))
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  $BIN/llama-server -m $M --load-mode dio --lazy-mode on -ngl 99 --fit off -c 131072 -fa on \
    -ctk q8_0 -ctv q8_0 -ub 512 -b 2048 -np 1 --spec-type draft-mtp --spec-draft-n-max 2 --spec-draft-vocab $n --port $PORT > $OUT/${TAG:-}server-$k-$n.log 2>&1 & SRV=$!
  for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
  echo "== N=$n (arm $k)"
  python3 $REPO/benchmarks/yasakani/llama_bench_match.py --host http://127.0.0.1:$PORT --model huihui --runs 2 2>&1 | tail -1
  python3 - $PORT $OUT/${TAG:-}text-$k-$n.txt <<'PY'
import json, sys, urllib.request, pathlib
port, out = sys.argv[1], sys.argv[2]
prompts = json.load(open(pathlib.Path.home()/"code/local-llm-benchmarks/benchmarks/yasakani/bench-prompts.json"))
with open(out, "w") as f:
    for p in prompts:
        text = p if isinstance(p, str) else p.get("prompt", p.get("text", json.dumps(p)))
        body = {"messages": [{"role": "user", "content": text}], "max_tokens": 512, "temperature": 0,
                "chat_template_kwargs": {"enable_thinking": False}}
        r = json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
            json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=1800))
        f.write(r["choices"][0]["message"]["content"] + "\n=====\n")
PY
  first=$(ls $OUT/${TAG:-}text-1-*.txt); cmp -s $first $OUT/${TAG:-}text-$k-$n.txt && echo "   text identical to arm 1" || echo "   TEXT DIFFERS from arm 1"
  kill $SRV; wait $SRV 2>/dev/null; SRV=""
done
