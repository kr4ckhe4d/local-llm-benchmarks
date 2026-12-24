#!/bin/bash
# HOOK (LABEL PORT OUTDIR, MODEL in the environment, set by run.sh): writing speed ~237K tokens deep (very-deep.py)
python3 "$(dirname "$0")/very-deep.py" "http://127.0.0.1:$2" "$MODEL" "$3/very-deep-$1.json" 2>&1
