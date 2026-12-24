#!/bin/bash
# best4.sh PID: after best3.sh (its pid), the drafting check on the stock Inkling once more, from places where the model is unsure of its next words (its first run had few of them)
cd "$(dirname "$0")" || exit 1
while kill -0 "$1" 2>/dev/null; do sleep 1; done
HOOK=$PWD/accuracy.sh CHECKS="law" ./run.sh run-law ink-w7
