#!/bin/bash
# after look3.sh (its pid as the argument): when Gemma's drafter should stop, one pass each
cd "$(dirname "$0")" || exit 1
while kill -0 "$1" 2>/dev/null; do sleep 2; done
REPS=1 SHORT=1 CHECKS=none ./run.sh run-look gem-x20 gem-x35 gem-x50 gem-x70
