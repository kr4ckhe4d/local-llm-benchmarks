#!/bin/bash
# best.sh INK GEMMA: the final setups. Each timed as run-now was (three passes, the long sessions, the standard test), then the accuracy checks (accuracy.sh):
# today's three setups only their KLD (never measured on both cards before), the new ones everything, then twelve minutes of mixed traffic on each new one
cd "$(dirname "$0")" || exit 1; I=ink-$1 H=hink-$1 G=gem-$2
./run.sh run-best $I $H $G
HOOK=$PWD/accuracy.sh CHECKS="kld" ./run.sh run-acc ink-now hink-now gem-now
HOOK=$PWD/accuracy.sh CHECKS="kld law write vision needle think" ./run.sh run-acc $I $H $G
HOOK=$PWD/accuracy.sh CHECKS="soak" MINUTES=12 ./run.sh run-soak $I $H $G
