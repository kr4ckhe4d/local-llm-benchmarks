#!/usr/bin/env bash
# kld.sh NAME CARD [server arguments]: how far the model's odds are from the original Inkling-2-Mini's (BF16), with ../chat-kld.py, the way Inkling's 6-bit build was scored (K=20)
set -u
H=$(cd "$(dirname "$0")" && pwd); N=${NEUTRINO:-/mnt/fast/neutrino2}; R=$H/..; name=$1 card=$2; shift 2; O=$N/runs/kld; mkdir -p $O; port=${PORT:-8098}
DRAFT=${DRAFT:-0} CTX=16384 $H/serve.sh $card $port "$@" > $O/$name.log 2>&1 & P=$!; trap 'kill $P 2>/dev/null; wait $P 2>/dev/null' EXIT
for _ in $(seq 240); do curl -sf -m1 http://127.0.0.1:$port/health > /dev/null && break; kill -0 $P 2>/dev/null || { echo "$name: no server"; tail -5 $O/$name.log; exit 1; }; sleep 0.25; done
PORT=$port K=20 TEMPLATE_KWARGS='{"reasoning_effort": 0}' python3 $R/chat-kld.py run "$name" external $O/$name.json --ref ${REF:-$R/inkling-radiance/chat-ref-bf16.json} | tail -4
python3 $R/chat-kld.py cmp ${REF:-$R/inkling-radiance/chat-ref-bf16.json} $O/$name.json
