#!/bin/bash
# HOOK for qwen4-sweep.py and ../agent-eval/run-radiance-preset.sh, called as NAME PORT OUTDIR. CHECKS lists what to run on this server:
#   kld     teacher-forced top-20 KLD against BF16's own answers (../chat-kld.py, ../qwen4-q6-quality/chat-ref-bf16.json), both cards as served
#   kldq    the same on every fourth prompt, for a quick look
#   write   the same probabilities while writing with drafts as while reading the text back? (write-check.py)
#   rewrite the same where the model mostly repeats an answer, so that nearly every step carries as many drafts as it may
#   bench   the standard speed test, greedy, thinking off (../radiance-q6/engine-bench.py)
#   par     one, two and three coding sessions at once (parallel.py)
#   soak    MINUTES (30) of mixed traffic, one to four sessions at once: does it ever freeze? (soak.py)
#   vision  the probe image and tool calls (../mistral5-nano/vision-tools.py)
#   needle  five facts hidden in DEPTHS tokens of text, all asked at once, then a summary at that depth (../radiance-long/needle.py)
#   think   the thinking levels: off, low, medium, high on one question
name=$1 port=$2 o=$3; D=$(cd "$(dirname "$0")" && pwd); B=$D/..; H=http://127.0.0.1:$port; export MODEL=${MODEL:-qwen4}; REF=${REF:-$B/qwen4-q6-quality/chat-ref-bf16.json}; NOTHINK='{"enable_thinking": false}'
for c in ${CHECKS:-kld vision needle}; do case $c in
  kld)    PORT=$port K=20 FORCE_TEMP=0 python3 $B/chat-kld.py run $name external $o/kld-$name.json --ref $REF 2>&1 | tail -1; python3 $B/chat-kld.py cmp $REF $o/kld-$name.json ;;
  kldq)   EVERY=${EVERY:-4} PORT=$port K=20 FORCE_TEMP=0 python3 $B/chat-kld.py run $name external $o/kldq-$name.json --ref $REF 2>&1 | tail -1; python3 $B/chat-kld.py cmp $REF $o/kldq-$name.json ;;
  write)  python3 $D/write-check.py $H $o/write-$name.json 2>&1 ;;
  rewrite) REPEAT=1 TOKENS=160 python3 $D/write-check.py $H $o/rewrite-$name.json 2>&1 ;;
  bench)  KW="${KW:-$NOTHINK}" DEPTHS=${BENCH_DEPTHS:-2048,32768,120000} $B/mistral5-nano/radiance/bench-hook.sh $name $port $o ;;
  par)    python3 $D/parallel.py $H $o $name 2>&1 ;;
  soak)   python3 $D/soak.py $H ${MINUTES:-30} $o/soak-$name.json 2>&1 ;;
  vision) HOST=$H python3 $B/mistral5-nano/vision-tools.py $MODEL > $o/vision-tools-$name.txt 2>&1; cut -c1-400 $o/vision-tools-$name.txt ;;
  needle) python3 $B/radiance-long/needle.py --host $H --model $MODEL --sizes ${DEPTHS:-120000,245000} --recall-tokens ${RECALL_TOKENS:-1500} --json $o/needle-$name.json 2>&1 ;;
  think)  for e in none low medium high; do curl -s $H/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"'$MODEL'","max_tokens":12288,"reasoning_effort":"'$e'","messages":[{"role":"user","content":"How many positive integers below 1000 are divisible by 7 but not by 11?"}]}' \
            | python3 -c 'import json,sys; r=json.load(sys.stdin); m=r["choices"][0]["message"]; print("  effort '$e':", len(m.get("reasoning_content") or m.get("reasoning") or ""), "characters of thinking, answer:", (m["content"] or "")[-120:].replace("\n"," "))'; done ;;
esac; done
