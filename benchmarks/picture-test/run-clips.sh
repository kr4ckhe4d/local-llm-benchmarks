#!/usr/bin/env bash
# run-clips.sh: the video questions on the three router models that take video, thinking off and low, three runs each, and the clip of 2026-12-19 (../video-probe) once more
cd "$(dirname "$0")"; mkdir -p results/video
for m in ${MODELS:-muse-glimmer-1.5-uncensored-radiance-iq4r-256k gemma4-12B-radiance-i8g-256k bonsai2.5-27B-ternary-vision-256k}; do for e in ${EFFORTS:-none low}; do
  date +%T; timeout 1500 python3 clip-test.py "$m" "$e" --runs "${RUNS:-3}" || echo "$m $e: failed"
  timeout 600 python3 ../video-probe/video-test.py "$m" "$e" | tee "results/video/$m.$e.probe.txt" | tail -1
done; done; date +%T; echo finished
