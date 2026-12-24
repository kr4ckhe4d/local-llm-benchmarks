#!/bin/bash
# HOOK (LABEL PORT OUTDIR, MODEL in the environment): six sampled replies at each of LENGTHS tokens (very-deep.py), the same texts and questions for every setup
for n in ${LENGTHS:-237000 180000 120000 60000 8000}; do echo "-- $n tokens $(date +%T)"; python3 "$(dirname "$0")/very-deep.py" "http://127.0.0.1:$2" "$MODEL" "$3/deep-$n-$1.json" $n 2>&1; done
