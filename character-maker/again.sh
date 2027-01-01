#!/bin/bash
# rebuilds the page of the characters named, all at once, from rigging on: again.sh NAME...
cd "$(dirname "$0")"; C=/mnt/fast/trellis2/characters; one() { mkdir -p $C/$1/log; timeout 80 blender -b --factory-startup --python rig.py -- $C/$1 > $C/$1/log/rig.log 2>&1; grep -E "Error|line [0-9]" $C/$1/log/rig.log && return 1; ./shrink.sh $C/$1 | sed "s/^/$1 /" && ./page.sh $C/$1 >/dev/null; }
for c in "$@"; do one "$c" & done; wait
