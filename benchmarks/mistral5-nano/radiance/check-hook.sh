#!/bin/bash
# HOOK for split-test.sh: greedy replies, then (NEEDLE=1) needle recall at ~120K tokens.
name=$1 port=$2 o=$3; D=$(dirname $0)
python3 $D/greedy.py $port $o/greedy-$name.json
[[ ${NEEDLE:-0} == 1 ]] && python3 $D/../../needle-test.py --host http://127.0.0.1:$port --depth 120000 2>&1 | tail -8
true
