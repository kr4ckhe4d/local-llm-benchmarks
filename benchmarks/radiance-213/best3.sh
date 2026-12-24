#!/bin/bash
# best3.sh PID: after best2.sh (its pid), Gemma's final setup (gem-l1): timed as run-now was, every accuracy check, twelve minutes of mixed traffic
cd "$(dirname "$0")" || exit 1
while kill -0 "$1" 2>/dev/null; do sleep 1; done
./run.sh run-best gem-l1
HOOK=$PWD/accuracy.sh CHECKS="kld law write vision needle think" ./run.sh run-acc gem-l1
HOOK=$PWD/accuracy.sh CHECKS="soak" MINUTES=12 ./run.sh run-soak gem-l1
