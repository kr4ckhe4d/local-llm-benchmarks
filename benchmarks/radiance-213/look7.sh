#!/bin/bash
# the drafter's window kept in the snapshots (Inkling, two passes), and Gemma with softened odds and a stop (one pass each)
cd "$(dirname "$0")" || exit 1
REPS=2 SHORT=1 CHECKS=none ./run.sh run-look ink-w7
REPS=1 SHORT=1 CHECKS=none ./run.sh run-look gem-r40 gem-r60
