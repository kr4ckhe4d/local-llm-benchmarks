#!/usr/bin/env bash
# Kernel trace of the MTP server's real decode (draft + verify passes) on the R9700 alone: one 512-token greedy answer,
# totals divided by the generated tokens (per-token numbers).
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode; OUT=$D/step28
BIN=${BIN:-$HOME/llama.cpp-q4dec/build/bin}
M=/mnt/fast/models/Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf
PORT=8099
$REPO/switch-model.sh stop >/dev/null; sleep 2
HIP_VISIBLE_DEVICES=1 LD_LIBRARY_PATH=$BIN LD_PRELOAD="/opt/rocm/lib/libamdhip64.so $D/libktrace.so" KTRACE_SKIP=0 KTRACE_DIV=512 \
  $BIN/llama-server -m $M --load-mode dio --lazy-mode on -ngl 99 --fit off -c 32768 -fa on -ctk q8_0 -ctv q8_0 \
  -ub 512 -b 2048 -np 1 --spec-type draft-mtp --spec-draft-n-max 2 --port $PORT > $OUT/server-trace.log 2>&1 & SRV=$!
for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
python3 - $PORT <<'PY'
import json, sys, urllib.request
port = sys.argv[1]
body = {"messages": [{"role": "user", "content": "Explain how a hash table works, with collision handling, in detail."}],
        "max_tokens": 512, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}, "ignore_eos": True}
r = json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
    json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=1800))
t = r["timings"]
print(f"predicted_n={t['predicted_n']} {t['predicted_per_second']:.2f} tok/s drafts {t.get('draft_n_accepted')}/{t.get('draft_n')}")
PY
kill $SRV; wait $SRV
grep -A40 "ktrace:" $OUT/server-trace.log | head -45
