#!/bin/bash
# HOOK for speed-sweep.py: the thinking levels as clients name them, on a puzzle, then the router's own thinking check.
name=$1 port=$2 o=$3; D=$(cd "$(dirname "$0")" && pwd); export HOST=http://127.0.0.1:$port MODEL=mistral5
{ python3 $D/effort.py - none minimal low medium high xhigh max; python3 $D/../../thinking-check.py --url $HOST --model $MODEL; } > $o/effort-$name.txt 2>&1; cat $o/effort-$name.txt
