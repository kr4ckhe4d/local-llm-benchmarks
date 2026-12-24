#!/bin/bash
# best8.sh: the rest of Gemma's measurement with fixed prices (gem-t30; its first pass is run-price/gem-t30-log's), then its checks: writing against reading, the drafting law, 12 minutes of mixed traffic
cd "$(dirname "$0")" || exit 1
REPS="2 3" SHORT=1 CHECKS=bench ./run.sh run-best gem-t30
HOOK=$PWD/accuracy.sh CHECKS="write law soak" MINUTES=12 ./run.sh run-acc gem-t30
