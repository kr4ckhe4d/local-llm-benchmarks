#!/bin/bash
# best5.sh PID: after best4.sh (its pid)
#   the recall test on both new Inklings again: they think even with thinking off, and 200 tokens cut their answers off (all five facts were in the thinking, 5/5, at both depths)
#   Gemma's stability run again: the first (run-soak/gem-l1-stopped) was ended after 7 minutes by a wrong rule in soak.py. A 119K-token prompt had waited 60 s behind others; the server was writing all along
#   the speed of the setups before these ~237K tokens deep (very-deep.py), for Gemma and the stock Inkling
cd "$(dirname "$0")" || exit 1
while kill -0 "$1" 2>/dev/null; do sleep 1; done
HOOK=$PWD/accuracy.sh CHECKS="needle" ./run.sh run-more ink-w7 hink-w7
HOOK=$PWD/accuracy.sh CHECKS="soak" MINUTES=12 ./run.sh run-soak gem-l1
HOOK=$PWD/deep240-hook.sh ./run.sh run-more gem-now ink-now
