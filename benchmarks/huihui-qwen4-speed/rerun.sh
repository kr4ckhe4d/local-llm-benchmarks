#!/bin/bash
# the tests of the new setup that a busy port kept from starting (see ../agent-eval/run-radiance-preset.sh): the failed coding task ten more times, twelve minutes of mixed traffic, and the regular model's accuracy;
# then the first looks at Inkling and Gemma
cd "$(dirname "$0")" || exit 1
TASK=click-func-type-message RUNS=10 HOOK=$PWD/one-task.sh TLABEL=huihui-qwen4-35B-A3B-iq6r-clickfunc-think ./run.sh run-clickfunc iq6
REPS=1 SHORT=1 CHECKS=soak MINUTES=12 ./run.sh run-soak iq6
MODEL=qwen4 HOOK=$PWD/accuracy.sh ./run.sh run-accuracy regular
echo "=== first looks"; exec ../radiance-213/first-looks.sh > ../radiance-213/first-looks.log 2>&1
