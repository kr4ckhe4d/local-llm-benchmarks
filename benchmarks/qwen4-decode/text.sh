#!/usr/bin/env bash
# Greedy outputs of the MTP router preset (2 GPUs, draft-mtp n-max 2) with an env switch off and on, then compared.
# MODEL=<gguf> replaces the Q6 file, BIN=<dir> the build.
#   SW=GGML_CUDA_FUSE_GDN_CONV setsid nohup benchmarks/qwen4-decode/text.sh > benchmarks/qwen4-decode/text-gdn-conv.log 2>&1 &
set -u
REPO=$HOME/code/local-llm-benchmarks; S=${OUT:-/tmp}; PORT=8097
BIN=${BIN:-$HOME/llama.cpp-q4dec/build/bin}
M=${MODEL:-$HOME/llama.cpp/models/Qwen4-35B-A3B/UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf}
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-server; }; done ) & MW=$!
SRV=""
trap 'kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for v in 0 1; do
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  env ${SW}=$v LD_LIBRARY_PATH=$BIN $BIN/llama-server -m $M --load-mode dio --lazy-mode on -ot per_layer_token_embd=CPU -ngl 99 --fit off -c 131072 -fa on \
    -ctk f16 -ctv f16 -ub 1024 -b 2048 -np 1 --spec-type draft-mtp --spec-draft-n-max 2 --port $PORT > $S/text-server-$v.log 2>&1 & SRV=$!
  for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
  python3 - $PORT $S/text-$v.txt <<'PY'
import json, sys, urllib.request, pathlib
port, out = sys.argv[1], sys.argv[2]
prompts = json.load(open(pathlib.Path.home()/"code/local-llm-benchmarks/benchmarks/yasakani/bench-prompts.json"))
items = prompts.items() if isinstance(prompts, dict) else enumerate(prompts)
with open(out, "w") as f:
    for k, p in items:
        text = p if isinstance(p, str) else p.get("prompt", p.get("text", json.dumps(p)))
        body = {"messages": [{"role": "user", "content": text}], "max_tokens": 512, "temperature": 0,
                "chat_template_kwargs": {"enable_thinking": False}}
        r = json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
            json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=1800))
        f.write(f"### {k}\n{r['choices'][0]['message']['content']}\n")
PY
  kill $SRV; wait $SRV 2>/dev/null; SRV=""
done
wc -c $S/text-0.txt $S/text-1.txt | head -2
cmp $S/text-0.txt $S/text-1.txt && echo "TEXT IDENTICAL" || echo "TEXT DIFFERS"
