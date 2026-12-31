#!/bin/bash
# the three 512K presets through the router itself: asked for by their 256K names first (../radiance-213/router-live.sh), then five facts in ~500K tokens; router-20261231/PRESET
D=$(cd "$(dirname "$0")" && pwd); cd "$D" || exit 1
for n in qwen4-35B-A3B-radiance-iq8r huihui-qwen4-35B-A3B-abliterated-radiance-iq6r qwen4-35B-A3B-radiance-iq6r; do o=$D/router-20261231/$n-512k
  ../radiance-213/router-live.sh $n-512k "$o" $n-256k
  python3 ../radiance-long/needle.py --host http://127.0.0.1:8090 --model $n-512k --sizes 500000 --recall-tokens 1500 --json "$o/needle-500k.json" | tee "$o/needle-500k.txt"; done; echo "all done $(date +%T)"
