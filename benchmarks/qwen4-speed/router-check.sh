#!/bin/bash
# The Qwen4 preset through the router itself (:8090) instead of a server of its own: the same tests as check-hooks.sh and qwen4-sweep.py.
# Usage: [MODEL=preset] router-check.sh [OUTDIR]. Needs the router up; the first request loads the model. The idle unload is tested apart, with
# ../mistral5-nano/radiance/router-idle.sh PRESET, because that one restarts the router.
set -u; D=$(cd "$(dirname "$0")" && pwd); B=$D/..; H=http://127.0.0.1:8090; M=${MODEL:-qwen4-35B-A3B-radiance-iq6r-256k}; o=${1:-$D/router-20261224}; mkdir -p "$o"
say() { echo "== $(date +%H:%M:%S) $*"; }
R="python3 $B/mistral5-nano/radiance/replay-bench.py --host $H --model $M"
say "coding turns, Mistral 5 Nano's saved sessions";   $R --rep 1 --json "$o/replay.json" | tee "$o/replay.txt"
say "coding turns, longer replies";                    $R --rep 2 --turns 6 --max-tokens 800 --json "$o/replay-800.json" | tee "$o/replay-800.txt"
say "coding turns, Qwen4's own saved sessions";        $R --rep 1 --runs-dir "$B/agent-eval/results/qwen4-35B-A3B-iq6r-think/runs" --json "$o/replay-own.json" | tee "$o/replay-own.txt"
say "router probe, short and 32K deep"
rm -f "$o/throughput.jsonl"; for d in 0 32000; do f=throughput$([ $d = 0 ] || echo -depth$d).txt
  python3 "$B/throughput-test.py" --host $H --model $M --runs 3 --depth $d --json "$o/throughput.jsonl" | tee "$o/$f"; done
say "standard speed test";                             python3 "$B/radiance-q6/engine-bench.py" --host $H --model $M --tests decode --json "$o/engine-bench.json" | tee "$o/engine-bench.txt"
say "image and tool calls";                            HOST=$H python3 "$B/mistral5-nano/vision-tools.py" $M | tee "$o/vision-tools.txt"
say "thinking levels";                                 HOST=$H MODEL=$M python3 "$B/mistral5-nano/radiance/effort.py" - none low medium high xhigh | tee "$o/effort.txt"
say "thinking, OpenAI and Anthropic requests";         python3 "$B/thinking-check.py" --url $H --model $M | tee "$o/thinking-check.txt"
say "five facts in 240K tokens";                       python3 "$B/radiance-long/needle.py" --host $H --model $M --sizes 245000 --recall-tokens 1500 --json "$o/needle.json" | tee "$o/needle.txt"
say done
