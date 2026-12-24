#!/bin/bash
# what is left once the coding test is done: the two setups in between (three passes of the coding turns, accuracy), then accuracy of the old, the new and the regular model
cd "$(dirname "$0")" || exit 1; [ -s chat-ref-bf16.json ] || { echo "no reference yet"; exit 1; }
REPS="1 2 3" HOOK=$PWD/accuracy.sh ./run.sh run-steps mtp df
HOOK=$PWD/accuracy.sh ./run.sh run-accuracy iq6 preset-20261224
MODEL=qwen4 HOOK=$PWD/accuracy.sh ./run.sh run-accuracy regular
