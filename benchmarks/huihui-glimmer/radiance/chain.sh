#!/usr/bin/env bash
# chain.sh CALIB_PID COPY_PID: waits for both, checks them, then convert.sh hf, grams, rad, heads. Stops at the first failure.
set -eu
cd "$(dirname "$0")"; trap '[[ $? == 0 ]] && echo "CHAIN OK $(date +%T)" || echo "CHAIN FAILED $(date +%T)"' EXIT
want=79b3cbeec074e08b073276ce6a21a493073511131482ec5a1713f330881e94a2; g=/mnt/fast/huihui-glimmer-src/Huihui-Muse-Glimmer-1.5-30B-abliterated-BF16.gguf
while kill -0 $2 2>/dev/null; do sleep 2; done
[[ $(sha256sum < $g | cut -d" " -f1) == "$want" ]] || { echo "bad copy"; exit 1; }; echo "copy checked"
./convert.sh hf
while kill -0 $1 2>/dev/null; do sleep 2; done
n=$(grep -l '"linears":"[^"]*\.mlp\.' /mnt/fast/huihui-glimmer-calib/st/*.safetensors -m1 -a | wc -l); echo "MLP calibration files: $n"; [[ $n == 104 ]] || exit 1
for h in 0-26 26-52; do grep -q 'after 42914 rows' /mnt/fast/huihui-glimmer-calib/calib-$h.log; done
./convert.sh grams; ./convert.sh rad; ./convert.sh heads
