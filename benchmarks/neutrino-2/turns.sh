#!/usr/bin/env bash
# turns.sh NAME CARD [server arguments] (START = how far into the conversations, 0.45 as in the tests of the other models; less is quicker): starts one server (serve.sh, whose settings come from the environment), replays the saved coding turns against it and stops it. TURNS, MAXTOK, REP and SKIP make it shorter.
# The test of the write-up, three passes: EFFORT=high TURNS=6 MAXTOK=800 REP=1 (2, 3) ./turns.sh NAME 1
set -u
H=$(cd "$(dirname "$0")" && pwd); N=${NEUTRINO:-/mnt/fast/neutrino2}; name=$1 card=$2; shift 2; O=$N/runs/$name; mkdir -p $O; port=${PORT:-8096}
$H/serve.sh $card $port "$@" > $O/server.log 2>&1 & P=$!; trap 'kill $P 2>/dev/null; wait $P 2>/dev/null' EXIT
for _ in $(seq 240); do curl -sf -m1 http://127.0.0.1:$port/health > /dev/null && break; kill -0 $P 2>/dev/null || { echo "$name: no server"; tail -5 $O/server.log; exit 1; }; sleep 0.25; done
python3 $H/../mistral5-nano/radiance/replay-bench.py --host http://127.0.0.1:$port --model neutrino-2 --rep ${REP:-1} --effort ${EFFORT:-medium} --turns ${TURNS:-2} --max-tokens ${MAXTOK:-300} --start ${START:-0.45} ${SKIP:+--skip $SKIP} --json $O/replay.json | sed "s/^/$name: /"
grep -aE "draft acceptance|statistics .*(ngram|dspark|draft)" $O/server.log | tail -${STATS:-3} | sed 's/^[^I]*I //' | cut -c1-260
