#!/usr/bin/env bash
# chain2.sh CALIB_PID: when calib.sh is done, the second half's attention recordings and the second build. Stops at the first failure.
set -eu
cd "$(dirname "$0")"; trap '[[ $? == 0 ]] && echo "CHAIN2 OK $(date +%T)" || echo "CHAIN2 FAILED $(date +%T)"' EXIT
while kill -0 $1 2>/dev/null; do sleep 1; done
for h in 0-26 26-52; do grep -q 'calib: 107 documents, 42914 tokens in' /mnt/fast/huihui-glimmer-calib/calib-$h.log || { echo "calibration $h is not complete"; exit 1; }; done
./attn-grams.sh $(seq 26 51)
./convert.sh attn
