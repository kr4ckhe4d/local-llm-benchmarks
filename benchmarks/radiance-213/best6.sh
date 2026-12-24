#!/bin/bash
# best6.sh PID: after live.sh (its pid). Gemma's new setup wrote slower than the old one ~240K tokens deep: what a guess costs at each length (gem-log), and the old setup on the same texts.
# Needs the router off and leaves it off
cd "$(dirname "$0")" || exit 1
while kill -0 "$1" 2>/dev/null; do sleep 1; done
~/llama.cpp/switch-model.sh stop; sleep 2
HOOK=$PWD/steps-hook.sh ./run.sh run-price gem-log
LENGTHS="180000 120000 60000 8000" HOOK=$PWD/lengths-hook.sh ./run.sh run-price gem-now
