#!/bin/bash
# best7.sh PID: after best6.sh (its pid): Gemma with fixed prices for a guess (gem-t30) at the same five lengths and on one pass of the coding turns
cd "$(dirname "$0")" || exit 1
while kill -0 "$1" 2>/dev/null; do sleep 1; done
HOOK=$PWD/steps-hook.sh ./run.sh run-price gem-t30-log
