#!/bin/bash
# best2.sh PID: (best.sh cut short) after the run of its accuracy checks that is under way (pid), Gemma in very long sessions, then the checks and the stability runs of the two new Inklings
cd "$(dirname "$0")" || exit 1
while kill -0 "$1" 2>/dev/null; do sleep 1; done
HOOK=$PWD/deep-hook.sh ./run.sh run-deep gem-now gem-r50
FIRST=1 HOOK=$PWD/deep-hook.sh ./run.sh run-deep gem-l1
HOOK=$PWD/accuracy.sh CHECKS="kld law write vision needle think" ./run.sh run-acc ink-w7 hink-w7
HOOK=$PWD/accuracy.sh CHECKS="soak" MINUTES=12 ./run.sh run-soak ink-w7 hink-w7
