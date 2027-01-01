#!/bin/bash
# rebuilds the characters named and measures their cloth at rest and in wind: cloth-check.sh NAME...
cd "$(dirname "$0")"; C=/mnt/fast/trellis2/characters; one() { c=$1; timeout 60 blender -b --factory-startup --python rig.py -- $C/$c > $C/test/rig-$c.txt 2>&1 && ./shrink.sh $C/$c >/dev/null 2>&1 && ./page.sh $C/$c >/dev/null 2>&1; grep -E 'RIG (loose|net|cut|leg)|Error|line [0-9]' $C/test/rig-$c.txt | sed "s/^/$c /"; W=420 timeout 60 ./look.sh $C/test/p-$c.png "$c:whole:probe.js" "$c:back:wind.js" "$c:back:-" 2>&1 | grep -o '{"[sp].*}'; }
for c in "$@"; do one "$c" & sleep .4; done; wait
