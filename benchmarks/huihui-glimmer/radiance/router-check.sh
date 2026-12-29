#!/usr/bin/env bash
# router-check.sh [OUT]: huihui's Glimmer as the router serves it (:8090, the first request loads it), with the tests the AtomicChat one had on 2026-12-24, so that the numbers
# compare: load, accuracy (on the port of the server the router started), coding turns in three passes, speeds, then picture + tools, thinking levels and the 24 questions side by side
# (nothing there is timed), and recall from a 245K-token prompt.
set -u; D=$(cd "$(dirname "$0")" && pwd); B=$D/../..; H=http://127.0.0.1:8090; M=${MODEL:-huihui-muse-glimmer-1.5-30B-abliterated-radiance-iq4r-256k}; O=$(realpath -m "${1:-$D/router-20261230}"); mkdir -p "$O"
KW='{"reasoning_effort": "low"}'; say() { echo "== $(date +%T) $*"; }
say "load, asked for by an alias"
python3 - "${ALIAS:-huihui-glimmer}" <<'P' | tee "$O/load.txt"
import json, sys, time, urllib.request
for text in ("What is 17*23? Answer with the number only.", "And 19*21? The number only."):
    b = {"model": sys.argv[1], "messages": [{"role": "user", "content": text}], "max_tokens": 12288, "temperature": 0}; t = time.time()
    r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8090/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=900))
    print(f"{text} {r['choices'][0]['message']['content']!r} after {time.time() - t:.2f} s", flush=True)
P
{ docker ps --format '{{.Image}}, {{.Status}}' -f name=radiance-router; awk '/^Unevictable/{printf "locked RAM %.1f GiB\n", $2/1048576} /^MemAvailable/{printf "RAM available %.1f GiB\n", $2/1048576}' /proc/meminfo
  for c in 0000:07:00.0 0000:03:00.0; do echo "$c $(($(cat /sys/bus/pci/devices/$c/mem_info_vram_used) / 1048576)) MiB"; done; } | tee -a "$O/load.txt"
P=$(pgrep -af radiance-child.py | grep -v pgrep | grep -oE -- '--port [0-9]+' | head -1 | cut -d' ' -f2); say "accuracy, one prompt at a time, on port $P"
PORT=$P K=20 FORCE_TEMP=0 TEMPLATE_KWARGS="$KW" python3 $B/chat-kld.py run huihui-glimmer-radiance-IQ4R-V4-attn external $O/kld.json --ref $D/chat-ref-q8-k20.json 2>&1 | tail -1
python3 $B/chat-kld.py cmp $D/chat-ref-q8-k20.json $O/kld.json | tee $O/kld.txt
say "coding turns, three passes"; rm -f $O/replay.txt
for r in 1 2 3; do python3 $B/mistral5-nano/radiance/replay-bench.py --host $H --model $M --turns 6 --max-tokens 800 --rep $r --json $O/replay-$r.json 2>&1 | tail -1 | tee -a $O/replay.txt; done
say "router probe, short and 32K deep"; rm -f $O/throughput.jsonl
for d in 0 32000; do python3 $B/throughput-test.py --host $H --model $M --runs 3 --depth $d --json $O/throughput.jsonl | tee $O/throughput$([ $d = 0 ] || echo -depth$d).txt; done
say "standard speed test"; python3 $B/radiance-q6/engine-bench.py --host $H --model $M --kwargs "$KW" --tests decode,prefill,depth --depths 2048,32768,65536 --json $O/engine-bench.json 2>&1 | tee $O/engine-bench.txt
say "picture and tools, thinking levels, 24 questions (side by side)"
HOST=$H python3 $B/mistral5-nano/vision-tools.py $M > $O/vision-tools.txt 2>&1 & python3 $B/huihui-glimmer/refusals-think.py $H $M $O/refusals.json > $O/refusals.txt 2>&1 &
{ HOST=$H MODEL=$M python3 $B/mistral5-nano/radiance/effort.py - none low medium high xhigh > $O/effort.txt 2>&1; python3 $B/thinking-check.py --url $H --model $M > $O/thinking-check.txt 2>&1; } & wait
cat $O/vision-tools.txt $O/effort.txt $O/thinking-check.txt | cut -c1-200; tail -1 $O/refusals.txt
say "five facts in 245K tokens"; python3 $B/radiance-long/needle.py --host $H --model $M --effort low --sizes 245000 --recall-tokens 4096 --json $O/needle.json | tee $O/needle.txt
say done
