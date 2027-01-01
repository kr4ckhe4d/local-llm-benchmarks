#!/usr/bin/env bash
# shrink.sh CHARDIR: web/raw.glb -> web/figure.glb (desktop) and web/figure-lite.glb (phones), side by side
set -euo pipefail; cd "$1/web"; G=/mnt/fast/trellis2/webtool/node_modules/.bin/gltf-transform
one() { local r=$1 t=$2 e=$3 n=$4; $G weld raw.glb $n-a.glb; $G simplify $n-a.glb $n-b.glb --ratio $r --error $e; $G resize $n-b.glb $n-b.glb --width $t --height $t --pattern 'map*'; $G resize $n-b.glb $n-b.glb --width $((t * 2)) --height $((t * 2)) --pattern 'painted*'; $G webp $n-b.glb $n-b.glb --quality 86; $G meshopt $n-b.glb $n.glb --level high; }
P=(); one 0.45 2048 0.0006 figure > figure.log 2>&1 & P+=($!); one 0.18 1024 0.0015 figure-lite > lite.log 2>&1 & P+=($!); for p in "${P[@]}"; do wait $p || { tail -5 figure.log lite.log; exit 1; }; done; ls -la figure.glb figure-lite.glb | awk '{print "WEB",$9,$5/1e6,"MB"}'
