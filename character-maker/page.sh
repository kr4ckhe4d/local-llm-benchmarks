#!/usr/bin/env bash
# page.sh CHARDIR: puts the finished web page together in CHARDIR/page (open through any web server)
set -euo pipefail; d=$1; here=$(dirname "$(readlink -f "$0")"); T=${THREE_DIR:-$HOME/code/pi-test/vendor/three}; p="$d/page"; mkdir -p "$p/vendor/three/build" "$p/vendor/three/examples/jsm"/{controls,loaders,libs,environments,utils}
cp "$here"/viewer/* "$p/"; cp "$T"/build/three.{module,core}.js "$p/vendor/three/build/"; cp "$T"/LICENSE "$p/vendor/three/"; for f in controls/OrbitControls loaders/GLTFLoader libs/meshopt_decoder.module environments/RoomEnvironment utils/BufferGeometryUtils utils/SkeletonUtils; do [ -f "$T/examples/jsm/$f.js" ] && cp "$T/examples/jsm/$f.js" "$p/vendor/three/examples/jsm/${f%/*}/"; done
cp "$d"/web/{figure.glb,figure-lite.glb,cloth.json,character.json} "$p/"; if [ -f "$d/web/hair.bin" ]; then cp "$d/web/hair.bin" "$p/"; else : > "$p/hair.bin"; fi; echo "PAGE $p $(du -shL "$p" | cut -f1)"
