#!/usr/bin/env bash
# 6-bit experts (2026-12-20, user: "Try 6-bit"): W4C (calibration source) -> Grams (calib.sh) -> IQ6R (GPTQ, both GPUs)
# -> KLD at tp1/tp2 against the Q8_0 reference -> speed at tp2 beside IQ4R-V4. Deletes W4C and the Grams after.
cd "$(dirname "$0")"; set -u
CD=/mnt/fast/cascade3-calib/st
./convert.sh w4c > convert-w4c-2.log 2>&1 || { echo "w4c failed"; exit 1; }
CD=$CD ./calib.sh > calib-2.log 2>&1
GPUS=0,1 CALIB_DIR=$CD ./convert.sh iq6r > convert-iq6r.log 2>&1 || { echo "iq6r failed"; tail -20 convert-iq6r.log; exit 1; }
docker run --rm -v /mnt/fast:/f alpine sh -c 'rm -rf /f/cascade3-calib /f/radiance-models/cascade-3/cascade3-w4c.rad'
OUT=$PWD/run-kld ARMS="rad-iq6r-tp2 rad-iq6r-tp1" KLD_REF=$PWD/chat-ref-q8-k20.json CTX=16384 ./compare.sh > run-kld-iq6r.log 2>&1
OUT=$PWD/run-speed-iq6r ARMS="rad-iq6r-tp2 rad-iq4r-v4-tp2 rad-iq6r-tp1" ./compare.sh > run-speed-iq6r.log 2>&1
echo "== chain3 done $(date -u +%T)"
