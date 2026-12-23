#!/bin/bash
# HOOK for speed-sweep.py: does this setup still answer properly? An image and tool calls, then five facts hidden in
# ~119K and ~248K tokens of code (needle-test.py, thinking as the server has it).
name=$1 port=$2 o=$3; D=$(cd "$(dirname "$0")" && pwd)
HOST=http://127.0.0.1:$port python3 "$(cd $D/.. && pwd)/vision-tools.py" mistral5 > $o/vision-tools-$name.txt 2>&1; cut -c1-400 $o/vision-tools-$name.txt
for depth in ${DEPTHS:-119000 248000}; do echo "needle $depth:"; python3 $D/../../needle-test.py --host http://127.0.0.1:$port --depth $depth 2>&1 | tee $o/needle-$name-$depth.txt | tail -7; done
