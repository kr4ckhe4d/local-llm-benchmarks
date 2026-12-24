#!/bin/bash
# live2.sh [PID]: after the process PID: the router started again and Gemma with fixed prices (gem-t30, since 2026-12-25 07:00) through it, as live.sh did for her first version (learned prices; its files are in run-more/gem-l1-router).
# very-deep.py comes after all the short conversations on the same server: the order in which the first version wrote 57 tok/s at 237K tokens instead of 67
cd "$(dirname "$0")" || exit 1; m=gemma4-12B-radiance-i8g-256k; O=router-20261225/$m; H=http://127.0.0.1:8090
[ -n "${1:-}" ] && while kill -0 "$1" 2>/dev/null; do sleep 1; done
[ -d run-more/gem-l1-router ] || { mv "$O" run-more/gem-l1-router; rm -f run-more/gem-l1-router/throughput*; }   # its probe figures are in all.log
curl -sf -m 3 $H/health >/dev/null || { setsid nohup ~/llama.cpp/switch-model.sh router > /dev/null 2>&1 < /dev/null & }
for _ in $(seq 120); do curl -sf -m 3 $H/health >/dev/null && break; sleep 1; done; echo "== $(date +%T) router: $(curl -s -m 5 $H/health)"
./router-live.sh $m "$O" gemma4-12b-bf16-vision-256k
echo "== $(date +%T) spoken words"; python3 audio-check.py $H $m | tee "$O/audio.txt"
echo "== $(date +%T) ~240K tokens deep"; python3 very-deep.py $H $m "$O/very-deep.json" | tee "$O/very-deep.txt"
echo "== all done $(date +%T)"
