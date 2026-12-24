#!/bin/bash
# HOOK for glimmer-sweep.py, called as NAME PORT OUTDIR. CHECKS (default: all) lists what to run on this server:
#   bench   the standard speed test, greedy, effort low, as on 2026-12-20 (../radiance-q6/engine-bench.py)
#   kld     teacher-forced top-20 KLD against the Q8_0's answers (../chat-kld.py, chat-ref-q8-k20.json)
#   kldq    the same on every fourth prompt (about a minute and a half), for finding where a difference comes from
#   sample  many short samples at temperature 1 (../mistral5-nano/radiance/sample-check.py): compare with an arm that does not draft
#   vision  the probe image and tool calls (../mistral5-nano/vision-tools.py)
#   needle  five facts hidden in DEPTHS tokens of text, all asked at once, then a summary at that depth (../radiance-long/needle.py)
name=$1 port=$2 o=$3; D=$(cd "$(dirname "$0")" && pwd); B=$D/..; H=http://127.0.0.1:$port; export MODEL=glimmer
for c in ${CHECKS:-bench kld sample vision needle}; do case $c in
  bench)  KW='{"reasoning_effort": "low"}' DEPTHS=${BENCH_DEPTHS:-2048,32768,65536} $B/mistral5-nano/radiance/bench-hook.sh $name $port $o ;;
  kld)    PORT=$port K=20 FORCE_TEMP=0 python3 $B/chat-kld.py run $name external $o/kld-$name.json --ref $D/chat-ref-q8-k20.json 2>&1 | tail -1
          python3 $B/chat-kld.py cmp $D/chat-ref-q8-k20.json $o/kld-$name.json ;;
  kldq)   EVERY=${EVERY:-4} PORT=$port K=20 FORCE_TEMP=0 python3 $B/chat-kld.py run $name external $o/kldq-$name.json --ref $D/chat-ref-q8-k20.json 2>&1 | tail -1
          python3 $B/chat-kld.py cmp $D/chat-ref-q8-k20.json $o/kldq-$name.json ;;
  sample) python3 $B/mistral5-nano/radiance/sample-check.py run $H $o/sample-$name.json ${N:-400} ;;
  vision) HOST=$H python3 $B/mistral5-nano/vision-tools.py glimmer > $o/vision-tools-$name.txt 2>&1; cut -c1-400 $o/vision-tools-$name.txt ;;
  needle) python3 $B/radiance-long/needle.py --host $H --model glimmer --sizes ${DEPTHS:-120000,245000} --recall-tokens 4096 --effort low --json $o/needle-$name.json 2>&1 ;;
esac; done
