#!/bin/bash
# the coupled Gemma setups again, with the plugin the 12B's file really uses (gemma4_bf16) patched too
cd "$(dirname "$0")" || exit 1
REPS=1 SHORT=1 CHECKS=none ./run.sh run-look gem-cpl3 gem-cpl5 gem-cpl7 gem-all7 gem-all12
