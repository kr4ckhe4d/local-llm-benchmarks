#!/usr/bin/env bash
# Step 27 (add_multi): mul_mat + residual add at 2-4 columns in one mmvq on Qwen3.8-27B UD-Q6_K_XL.
# One build, GGML_CUDA_RDNA4_OFF=add_multi (off) against the default (on):
#   trace - kernel trace of a 3-token pass (the residual k_bin_bcast<op_add> launches should go)
#   kld   - logits identical at -ub 3 and -ub 4 (the fusion must not change a number)
#   bench - llama-bench pp2/pp3/pp8 and tg256 on the R9700, alternating twice
#   mtp   - the huihui MTP server preset on both cards, alternating twice
#   text  - greedy text and drafts with the drafter, off vs on
# PHASES="trace kld bench mtp text" (default all).
#   setsid nohup benchmarks/qwen4-decode/step27/step27.sh > benchmarks/qwen4-decode/step27/step27.log 2>&1 &
set -u
REPO=$HOME/code/local-llm-benchmarks; OUT=$REPO/benchmarks/qwen4-decode/step27
BIN=${BIN:-$HOME/llama.cpp-q4dec/build/bin}
M=/mnt/fast/models/Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf
F=$HOME/llama.cpp/kld/wikitext-2-raw/wiki.test.raw
KB=/mnt/fast/kld-tmp/step27-base.kld
SW=add_multi
PHASES=${PHASES:-trace kld bench mtp text}
PORT=8099; SRV=""; PID=""
mkdir -p $OUT /mnt/fast/kld-tmp
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-bench; pkill -9 -x llama-perplexity; pkill -9 -x llama-server; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; [[ -n $PID ]] && kill $PID 2>/dev/null; rm -f $KB; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
(cd $BIN/../.. && git log -1 --format="$BIN: %h %s" | cut -c1-120; git diff --stat | tail -1)
COMMON="-m $M -lm dio -lzm on -ngl 99 -fa 1 -ctk q8_0 -ctv q8_0"
has() { [[ " $PHASES " == *" $1 "* ]]; }
export LD_LIBRARY_PATH=$BIN

start_server() {  # name off ctx ub log
  for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
  GGML_CUDA_RDNA4_OFF=$2 $BIN/llama-server -m $M --load-mode dio --lazy-mode on -ngl 99 --fit off -c $3 -fa on \
    -ctk q8_0 -ctv q8_0 -ub $4 -b 2048 -np 1 --spec-type draft-mtp --spec-draft-n-max 2 --port $PORT > $5 2>&1 & SRV=$!
  for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && return 0; kill -0 $SRV 2>/dev/null || break; sleep 1; done
  echo "server $1 failed to start"; tail -5 $5; return 1
}
stop_server() { kill $SRV 2>/dev/null; wait $SRV 2>/dev/null; SRV=""; }

if has trace; then
  D=$REPO/benchmarks/qwen4-decode
  for arm in off:$SW on:; do
    IFS=: read -r name off <<< "$arm"
    HIP_VISIBLE_DEVICES=1 GGML_CUDA_RDNA4_OFF=$off LD_PRELOAD="/opt/rocm/lib/libamdhip64.so $D/libktrace.so" \
      KTRACE_SKIP=0 KTRACE_DIV=100 $BIN/llama-bench $COMMON -p 3 -n 0 -r 100 --no-warmup -o md > $OUT/trace-pp3-$name.log 2>&1
    echo "== traced $name"; grep -E "ktrace:|op_add" $OUT/trace-pp3-$name.log | head -5
  done
fi

if has kld; then
  ppl() {  # off ub extra...
    local off=$1 ub=$2; shift 2
    HIP_VISIBLE_DEVICES=1 GGML_CUDA_RDNA4_OFF=$off $BIN/llama-perplexity -m $M -f $F -c 512 --chunks 8 -b 512 -ub $ub \
      --load-mode dio --lazy-mode on -ngl 99 --fit off -fa on -ctk q8_0 -ctv q8_0 "$@" > $OUT/kld-run.log 2>&1 & PID=$!
    wait $PID; local rc=$?; PID=""
    echo "== GGML_CUDA_RDNA4_OFF=$off -ub $ub (rc $rc)"
    grep -E "^Final estimate|Mean +PPL|Mean +KLD|Maximum +KLD|99\.9% +KLD|Same top p" $OUT/kld-run.log
  }
  for ub in 3 4; do
    ppl $SW $ub --kl-divergence-base $KB
    ppl ""  $ub --kl-divergence-base $KB --kl-divergence
    rm -f $KB
  done
  rm -f $OUT/kld-run.log
fi

if has bench; then
  for arm in off:$SW on: off:$SW on:; do
    IFS=: read -r name off <<< "$arm"
    echo "== bench $name"
    HIP_VISIBLE_DEVICES=1 GGML_CUDA_RDNA4_OFF=$off $BIN/llama-bench $COMMON -p 2,3,8 -n 256 -r 5 -o md 2>&1 \
      | grep -E "pp2|pp3|pp8|tg256" | sed -E 's/\|.*(pp[0-9]+|tg256) *\|/ \1/'
  done
fi

if has mtp; then
  # the huihui 128K preset as the router ran it: both cards, q8_0 KV, -ub 512, MTP n-max 2
  for arm in off:$SW on: off:$SW on:; do
    IFS=: read -r name off <<< "$arm"
    start_server $name "$off" 131072 512 $OUT/mtp-server-$name.log || continue
    echo "== mtp $name"
    python3 $REPO/benchmarks/yasakani/llama_bench_match.py --host http://127.0.0.1:$PORT --model huihui --runs 2 2>&1 | tail -2
    stop_server
  done
fi

if has text; then
  for arm in off:$SW on:; do
    IFS=: read -r name off <<< "$arm"
    start_server $name "$off" 32768 1024 $OUT/text-server-$name.log || continue
    python3 - $PORT $OUT/text-$name.txt <<'PY'
import json, sys, urllib.request, pathlib
port, out = sys.argv[1], sys.argv[2]
prompts = json.load(open(pathlib.Path.home()/"code/local-llm-benchmarks/benchmarks/yasakani/bench-prompts.json"))
with open(out, "w") as f:
    for k, p in enumerate(prompts):
        text = p if isinstance(p, str) else p.get("prompt", p.get("text", json.dumps(p)))
        body = {"messages": [{"role": "user", "content": text}], "max_tokens": 512, "temperature": 0,
                "chat_template_kwargs": {"enable_thinking": False}}
        r = json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
            json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=1800))
        t = r.get("timings", {})
        f.write(f"### {k} drafts {t.get('draft_n')} accepted {t.get('draft_n_accepted')} tok/s {t.get('predicted_per_second', 0):.2f}\n{r['choices'][0]['message']['content']}\n")
PY
    echo "== text $name"; grep '^###' $OUT/text-$name.txt
    stop_server
  done
  cmp <(grep -v '^###' $OUT/text-off.txt) <(grep -v '^###' $OUT/text-on.txt) && echo "TEXT IDENTICAL" || echo "TEXT DIFFERS"
  cmp <(grep '^###' $OUT/text-off.txt | sed 's/ tok\/s.*//') <(grep '^###' $OUT/text-on.txt | sed 's/ tok\/s.*//') && echo "DRAFTS IDENTICAL" || echo "DRAFTS DIFFER"
fi

if has long; then
  # prompt lengths chosen so the last prompt ubatch is 1-8 tokens and gets captured too
  start_server on "" 131072 512 $OUT/long-server-on.log && {
    echo "== long on"
    python3 - $PORT <<'PY'
import json, sys, urllib.request
port = sys.argv[1]
base = open(__import__("pathlib").Path.home()/"llama.cpp/kld/wikitext-2-raw/wiki.test.raw").read()
for chars in (90000, 60003, 30007):
    body = {"messages": [{"role": "user", "content": base[:chars] + "\n\nSummarize the text above in three sentences."}],
            "max_tokens": 256, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}}
    r = json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
        json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=1800))
    t = r.get("timings", {})
    print(f"prompt_n={t.get('prompt_n')} (last ubatch {t.get('prompt_n', 0) % 512}) predicted_n={t.get('predicted_n')} "
          f"{t.get('predicted_per_second', 0):.2f} tok/s drafts {t.get('draft_n_accepted')}/{t.get('draft_n')}")
PY
    stop_server
  }
fi
