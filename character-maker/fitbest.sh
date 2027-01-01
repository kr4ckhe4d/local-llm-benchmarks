#!/usr/bin/env bash
# fitbest.sh CHARDIR: fits the body at several sizes side by side and keeps the best
set -euo pipefail; d=$1; here=$(dirname "$(readlink -f "$0")"); P=()
for s in 0.82 0.90 0.97 1.04 1.12 1.20; do mkdir -p "$d/try/$s"; SIZE=$s OUT="$d/try/$s" OMP_NUM_THREADS=2 blender -b --python "$here/fitbody.py" -- "$d" "$d/figure.glb" > "$d/try/$s/log" 2>&1 & P+=($!); done; wait "${P[@]}" || true
best=$(grep -H SCORE "$d"/try/*/log | sed -E 's#.*/try/([^/]+)/log:SCORE ([0-9.]+) .*#\2 \1#' | sort -n | tee /dev/stderr | head -1 | cut -d' ' -f2); [ -n "$best" ] || { tail -5 "$d"/try/*/log; exit 1; }
cp "$d/try/$best"/{fit.npz,fit-front.png,fit-left.png} "$d/"; grep BODY "$d/try/$best/log"; echo "FIT kept size $best"
