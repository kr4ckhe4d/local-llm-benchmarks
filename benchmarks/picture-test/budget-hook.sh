#!/bin/bash
# HOOK for ../agent-eval/run-radiance-preset.sh (LABEL PORT OUTDIR, MODEL in the environment, TOKENS = the budget in the yaml): the picture test against one server outside the router
HOST=http://127.0.0.1:$2 python3 "$(dirname "$0")/picture-test.py" "$MODEL" none --tokens "$TOKENS" --tag "t$TOKENS" | cut -c1-900
