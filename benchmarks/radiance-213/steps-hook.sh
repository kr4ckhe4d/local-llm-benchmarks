#!/bin/bash
# HOOK (LABEL PORT OUTDIR, MODEL in the environment): lengths-hook.sh, then one pass of the saved coding turns; for a server that logs every step (gem-log, read by steps.py)
D=$(cd "$(dirname "$0")" && pwd); "$D/lengths-hook.sh" "$@"; echo "-- coding turns $(date +%T)"; REPS=1 CHECKS=none "$D/measure.sh" "$@"
