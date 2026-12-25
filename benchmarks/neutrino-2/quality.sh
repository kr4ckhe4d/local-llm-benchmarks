#!/usr/bin/env bash
# quality.sh CARD PORT think|off [TASKS]: the coding tasks of ../agent-eval on Neutrino-2, with the makers' sampling and their closing line when a thought reaches its limit (serve.sh)
#   think = the 8 hardest tasks x3 at effort high, up to 12,288 tokens of thinking a reply (the makers' limit for high) | off = effort 0, up to 1,024 tokens (what Inkling had for its 47/63), all 21 tasks x3 or TASKS
# The tasks can be shared out over two cards: both add to the same results file, and "agent_eval.py rescore neutrino-2" writes the summary of all of them afterwards.
set -u
H=$(cd "$(dirname "$0")" && pwd); A=$H/..; card=$1 port=$2 w=$3; O=${OUT:-/mnt/fast/neutrino2/runs/quality-$w-$card}; mkdir -p "$O"
curl -s -m1 http://127.0.0.1:$port/health > /dev/null && { echo "port $port is taken"; exit 1; }
limit=12288; [ "$w" = off ] && limit=1024
CTX=131072 "$H/serve.sh" "$card" "$port" --reasoning-budget $limit > "$O/server.log" 2>&1 & P=$!; trap 'kill $P 2>/dev/null; wait $P 2>/dev/null' EXIT
for _ in $(seq 240); do curl -sf -m1 http://127.0.0.1:$port/health > /dev/null && break; kill -0 $P 2>/dev/null || { echo "no server"; tail -5 "$O/server.log"; exit 1; }; sleep 0.25; done
if [ "$w" = think ]; then MODEL=neutrino-2 LABEL=neutrino-2-think EFFORT=high "$A/deepseek-v41-1214/hook-think.sh" neutrino "$port" "$O"
else python3 "$A/agent-eval/agent_eval.py" run --host http://127.0.0.1:$port --model neutrino-2 --label neutrino-2 --repeats 3 --resume ${4:+--tasks $4} > "$O/agent-eval.log" 2>&1; tail -26 "$O/agent-eval.log"; fi
