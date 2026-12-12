#!/usr/bin/env bash
# The three huihui ports (gdn_out with silu, glu_mixed, norm_q8) on Qwen3.8-27B UD-Q6_K_XL: kernel traces, KLD
# identity, llama-bench A/B against the router build, the MTP server preset, and greedy text with the drafter.
# PHASES="trace kld bench mtp text" (default all); OUT=<dir> for the logs (default this folder).
#   setsid nohup benchmarks/qwen4-decode/huihui/ports.sh > benchmarks/qwen4-decode/huihui/ports.log 2>&1 &
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode; H=$D/huihui
OUT=${OUT:-$H}
OLD=${OLD:-$HOME/llama.cpp/build/bin}          # the router build (fusions before these ports)
NEW=${NEW:-$HOME/llama.cpp-q4dec/build/bin}
M=/mnt/fast/models/Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf
F=$HOME/llama.cpp/kld/wikitext-2-raw/wiki.test.raw
KB=/mnt/fast/kld-tmp/huihui-ub1.kld
SW3=gdn_out,glu_mixed,norm_q8
PHASES=${PHASES:-trace kld bench mtp text}
PORT=8099; SRV=""; PID=""
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-bench; pkill -9 -x llama-perplexity; pkill -9 -x llama-server; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; [[ -n $SRV ]] && kill $SRV 2>/dev/null; [[ -n $PID ]] && kill $PID 2>/dev/null; rm -f $KB; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
for b in $OLD $NEW; do (cd $b/../.. && git log -1 --format="$b: %h %s" | cut -c1-120; git diff --stat | tail -1); done
COMMON="-m $M -lm dio -lzm on -ngl 99 -fa 1 -ctk q8_0 -ctv q8_0"
has() { [[ " $PHASES " == *" $1 "* ]]; }

if has trace; then
  for arm in new: off3:$SW3; do
    name=${arm%%:*}; off=${arm#*:}
    for B in "tg 128 -p 0 -n 128 -r 1" "pp3 100 -p 3 -n 0 -r 100"; do
      set -- $B; t=$1; div=$2; shift 2
      HIP_VISIBLE_DEVICES=1 GGML_CUDA_RDNA4_OFF=$off LD_LIBRARY_PATH=$NEW LD_PRELOAD="/opt/rocm/lib/libamdhip64.so $D/libktrace.so" \
        KTRACE_SKIP=0 KTRACE_DIV=$div $NEW/llama-bench $COMMON "$@" --no-warmup -o md > $OUT/ports-trace-$t-$name.log 2>&1
    done
    echo "== traced $name $(date -u +%T)"
  done
fi

if has kld; then
  kld() {  # name bin off ub extra...
    local name=$1 bin=$2 off=$3 ub=$4; shift 4
    echo "== $name GGML_CUDA_RDNA4_OFF=$off -ub $ub"
    HIP_VISIBLE_DEVICES=1 GGML_CUDA_RDNA4_OFF=$off LD_LIBRARY_PATH=$bin $bin/llama-perplexity -m $M -f $F -c 512 --chunks 8 -b 512 -ub $ub \
      --load-mode dio --lazy-mode on -ngl 99 --fit off -fa on "$@" > $OUT/kld-run.log 2>&1 & PID=$!
    wait $PID; PID=""
    grep -E "^Final estimate|Mean +PPL|Mean +KLD|99\.9% +KLD|Same top p|RMS Δp" $OUT/kld-run.log
  }
  kld old $OLD "" 1 --kl-divergence-base $KB
  kld new $NEW "" 1 --kl-divergence-base $KB --kl-divergence
  kld old $OLD "" 3 --kl-divergence-base $KB --kl-divergence
  kld new $NEW "" 3 --kl-divergence-base $KB --kl-divergence
  rm -f $KB $OUT/kld-run.log
fi

if has bench; then
  # build against build, then each port off in the new build
  for arm in old:$OLD: new:$NEW: old:$OLD: new:$NEW: new-gdn_out:$NEW:gdn_out new-glu_mixed:$NEW:glu_mixed \
             new-norm_q8:$NEW:norm_q8 new:$NEW: new-gdn_out:$NEW:gdn_out new-glu_mixed:$NEW:glu_mixed new-norm_q8:$NEW:norm_q8 new:$NEW:; do
    IFS=: read -r name bin off <<< "$arm"
    echo "== $name"
    HIP_VISIBLE_DEVICES=1 GGML_CUDA_RDNA4_OFF=$off LD_LIBRARY_PATH=$bin $bin/llama-bench $COMMON -p 3 -n 256 -r 5 -o md 2>&1 \
      | grep -E "pp3|tg256" | sed -E 's/\|.*(pp3|tg256) *\|/ \1/'
  done
fi

if has mtp; then
  # the huihui 128K preset as the router runs it: both cards, q8_0 KV, -ub 512, MTP (n-max 2, llama-server's default)
  for arm in old:$OLD new:$NEW old:$OLD new:$NEW; do
    IFS=: read -r name bin <<< "$arm"
    for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
    LD_LIBRARY_PATH=$bin $bin/llama-server -m $M --load-mode dio --lazy-mode on -ngl 99 --fit off -c 131072 -fa on \
      -ctk q8_0 -ctv q8_0 -ub 512 -b 2048 -np 1 --spec-type draft-mtp --spec-draft-n-max 2 --port $PORT > $OUT/ports-mtp-server-$name.log 2>&1 & SRV=$!
    for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
    echo "== mtp $name"
    python3 $REPO/benchmarks/yasakani/llama_bench_match.py --host http://127.0.0.1:$PORT --model huihui --runs 2 2>&1 | tail -2
    kill $SRV; wait $SRV 2>/dev/null; SRV=""
  done
fi

if has text; then
  for arm in old:$OLD new:$NEW; do
    IFS=: read -r name bin <<< "$arm"
    for i in $(seq 60); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
    LD_LIBRARY_PATH=$bin $bin/llama-server -m $M --load-mode dio --lazy-mode on -ngl 99 --fit off -c 32768 -fa on \
      -ctk q8_0 -ctv q8_0 -ub 1024 -b 2048 -np 1 --spec-type draft-mtp --spec-draft-n-max 2 --port $PORT > $OUT/ports-text-server-$name.log 2>&1 & SRV=$!
    for i in $(seq 300); do curl -sf -m2 http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
    python3 - $PORT $OUT/ports-text-$name.txt <<'PY'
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
        f.write(f"### {k} drafts {t.get('draft_n')} accepted {t.get('draft_n_accepted')}\n{r['choices'][0]['message']['content']}\n")
PY
    grep '^###' $OUT/ports-text-$name.txt
    kill $SRV; wait $SRV 2>/dev/null; SRV=""
  done
  cmp <(grep -v '^###' $OUT/ports-text-old.txt) <(grep -v '^###' $OUT/ports-text-new.txt) && echo "TEXT IDENTICAL" || echo "TEXT DIFFERS"
fi
