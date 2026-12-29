#!/usr/bin/env bash
# final-checks.sh: the config that is served in the end (plain names in the template's examples), through the router: agent-eval's 8 hardest tasks x3 at xhigh, three at a time, then the picture test, the
# video test and the four single pictures timed alone. On 2026-12-30 the picture test ran next to the coding, which was a mistake: the vision tower sits in RAM, every picture stalls the other requests, and
# the three agents together fell to ~70 tok/s. One after the other is quicker. Logs: final-coding.log, final-pictures.log, video-after.log.
D=$(cd "$(dirname "$0")" && pwd); B=$(cd $D/../.. && pwd); export MODEL=huihui-muse-glimmer-1.5-30B-abliterated-radiance-iq4r-256k
echo "== $(date +%T) coding"; LABEL=huihui-glimmer-1.5-iq4r-think $D/hook-coding.sh huihui-glimmer-1.5-iq4r-think 8090 $B/agent-eval/run-huihui-glimmer-think
cd $B/picture-test; echo "== $(date +%T) pictures"; timeout 3000 python3 picture-test.py $MODEL none | tail -12
echo "== $(date +%T) video"; MODELS=$MODEL EFFORTS=none ./run-clips.sh | tail -14; echo "== $(date +%T) done"
