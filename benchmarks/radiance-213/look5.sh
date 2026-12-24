#!/bin/bash
# after look4.sh (its pid as the argument): does copying earlier text help Inkling? two passes each
cd "$(dirname "$0")" || exit 1
while kill -0 "$1" 2>/dev/null; do sleep 2; done
REPS="1 2" SHORT=1 CHECKS=none ./run.sh run-look ink-b7 ink-b15
