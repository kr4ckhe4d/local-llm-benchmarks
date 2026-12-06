#!/usr/bin/env bash
# Output gate: greedy text of the router build vs the qwen4-decode build, 4 prompts x 300 tokens, R9700 alone, no drafter.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode
M=$HOME/llama.cpp/models/Qwen4-35B-A3B/UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf
export HIP_VISIBLE_DEVICES=1; PORT=8099; SRV=""
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; [[ -n $SRV ]] && kill -9 $SRV; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for arm in base:$HOME/llama.cpp/build/bin new:$HOME/llama.cpp-q4dec/build/bin; do
  name=${arm%%:*}; bin=${arm#*:}
  $bin/llama-server -m $M --load-mode dio --lazy-mode on -ot per_layer_token_embd=CPU -ngl 99 --fit off -c 8192 -fa on \
    -ctk f16 -ctv f16 -np 1 --port $PORT > $D/gate-server-$name.log 2>&1 & SRV=$!
  for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
  python3 - $PORT $D/gate-$name.json <<'PY'
import json, sys, urllib.request
port, out = sys.argv[1], sys.argv[2]
P = ["Explain how a hash map handles collisions.", "Write a Python function that merges overlapping intervals.",
     "Tell a short story about a lighthouse keeper.", "Prove that the square root of 2 is irrational."]
res = []
for p in P:
    body = {"messages": [{"role": "user", "content": p}], "max_tokens": 300, "temperature": 0, "top_k": 1,
            "chat_template_kwargs": {"enable_thinking": False}}
    r = urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
        json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=600)
    res.append(json.load(r)["choices"][0]["message"]["content"])
json.dump(res, open(out, "w"), indent=1)
PY
  kill $SRV; wait $SRV 2>/dev/null; SRV=""; sleep 3
done
python3 - $D/gate-base.json $D/gate-new.json <<'PY'
import json, sys
a, b = (json.load(open(f)) for f in sys.argv[1:3])
for i, (x, y) in enumerate(zip(a, b)):
    n = next((k for k in range(min(len(x), len(y))) if x[k] != y[k]), None)
    print(f"prompt {i}: {'identical' if x == y else f'differs at char {n} of {len(x)}'}")
PY
