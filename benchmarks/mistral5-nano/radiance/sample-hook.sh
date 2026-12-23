#!/bin/bash
# HOOK for speed-sweep.py: many short samples of the same prompts (sample-check.py), to compare a drafting setup with drafting off
name=$1 port=$2 o=$3; python3 "$(dirname "$0")/sample-check.py" run http://127.0.0.1:$port $o/sample-$name.json ${N:-400}
