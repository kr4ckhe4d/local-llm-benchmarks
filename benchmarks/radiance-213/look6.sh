#!/bin/bash
# after look5.sh (its pid as the argument): Gemma's drafter stopped earlier or its odds softened, one pass each
cd "$(dirname "$0")" || exit 1
while kill -0 "$1" 2>/dev/null; do sleep 2; done
REPS=1 SHORT=1 CHECKS=none ./run.sh run-look gem-q15 gem-q20 gem-x85 gem-x95
