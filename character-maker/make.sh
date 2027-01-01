#!/usr/bin/env bash
# pytools: uv venv --python 3.13 /mnt/fast/trellis2/pytools && uv pip install --python /mnt/fast/trellis2/pytools/bin/python "numba>=0.61" scipy opencv-python-headless pillow
# make.sh PICTURE NAME [FROM]: a picture of one standing person or creature on two legs -> a web page with the 3D figure, idle loop and live cloth.
# FROM = figure | look | fit | label | face | costume | hair | rig | page : start again from that step (default: the first one not done yet).
# The figure step needs the R9700 for itself: the model router is stopped for about 2 minutes and always started again.
set -euo pipefail; here=$(dirname "$(readlink -f "$0")"); cd "$here"; T=/mnt/fast/trellis2; SW=$(readlink -f ../switch-model.sh); pic=$(readlink -f "$1"); n=$2; from=${3:-}; [[ $n =~ ^[a-z0-9-]+$ ]] || { echo "NAME: small letters, digits and - only"; exit 2; }
d=$T/characters/$n; mkdir -p "$d/log"; S=(figure look fit label face costume hair rig page); t0=$SECONDS; start=0
if [ -n "$from" ]; then for i in "${!S[@]}"; do [ "${S[$i]}" = "$from" ] && start=$i && ok=1; done; [ "${ok:-}" ] || { echo "no step called $from"; exit 2; }; else for s in "${S[@]}"; do [ -f "$d/log/$s.done" ] && start=$((start+1)) || break; done; fi
B="blender -b --factory-startup --python"; up=""; back() { [ -n "$up" ] && { "$SW" router nothink > "$d/log/router.log" 2>&1 || echo "The router did not come back: run $SW start"; up=""; }; true; }; trap back EXIT
figure() {
  cp "$pic" "$d/source.${pic##*.}"; cp "$pic" "$T/in/char-$n.${pic##*.}"
  if pgrep -x llama-server >/dev/null; then up=1; "$SW" stop > "$d/log/stop.log" 2>&1; sleep 2; fi
  (cd $T && NAME=trellis2-char ./run.sh "ulimit -c 0; export HSA_ENABLE_COREDUMP=0; source env.sh && python generate.py /work/in/char-$n.${pic##*.} /work/characters/$n/figure.glb --pipeline 1024_cascade --decimation 500000 --texture-size 4096 --profile all-gpu --no-stream --seed ${SEED:-42} --report /work/characters/$n/figure.json"); back
}
look() { $B views.py -- "$d/figure.glb" "$d" 1.75; for i in $(seq 60); do curl -sf -m 2 http://127.0.0.1:8090/v1/models >/dev/null && break; sleep 2; done; python3 look.py "$d" "$d"/source.*; }
fit() { ./fitbest.sh "$d"; }
label() { $B patches.py -- "$d"; python3 label.py "$d"; }
face() {   # the picture painted back on, and eyes that move; the head, body and eyes are lined up first
  local P=$T/pytools/bin/python; cp mask.py "$T/characters/mask.py"
  if ! "$P" -c 'import sys; from PIL import Image; sys.exit(Image.open(sys.argv[1]).convert("RGBA").getchannel("A").getextrema()[0] > 127)' "$d"/source.*; then (cd $T && NAME=trellis2-mask ./run.sh "source env.sh && HIP_VISIBLE_DEVICES=-1 python /work/characters/mask.py /work/characters/$n/$(basename "$d"/source.*) /work/characters/$n/mask.png"); fi
  "$P" camera.py "$d"; "$P" eyes.py "$d"; "$P" paint.py "$d"; "$P" eyeset.py "$d"
}
costume() { $B pieces.py -- "$d" measure; python3 costume.py "$d" "${ROUNDS:-2}"; }
hair() { $B hair.py -- "$d"; }
rig() { $B rig.py -- "$d"; ./shrink.sh "$d"; }
page() { ./page.sh "$d"; }
for ((i=start; i<${#S[@]}; i++)); do s=${S[$i]}; t=$SECONDS; echo "== $s"; if ( set -euo pipefail; trap back EXIT; $s ) > "$d/log/$s.log" 2>&1 && ! grep -qE "^(Traceback|Error: Python)|Error: script failed" "$d/log/$s.log"; then touch "$d/log/$s.done"; grep -E '^(LOOK|FIT|BODY 39|PATCH|LABEL|COSTUME|HAIR|CAMERA|EYES|PAINT [0-9t]|RIG (net|new|loose|feet)|WEB|PAGE)' "$d/log/$s.log" || true; echo "   $((SECONDS-t)) s"; else echo "STOPPED at $s, see $d/log/$s.log:"; grep -vE '^\s*$|Blender quit' "$d/log/$s.log" | tail -6; exit 1; fi; done
echo "Done in $((SECONDS-t0)) s. To look at it: cd $d/page && python3 -m http.server 8123, then open http://localhost:8123/"
