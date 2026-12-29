#!/usr/bin/env bash
# huihui's abliterated Muse Glimmer 1.5 30B, UD-Q6_K_XL, on llama.cpp: speed, pictures + tool calls, 24 questions a stock model may turn down.
# On its own port; starts nothing else and leaves the router alone (refuses to run when something holds the cards).
# LAYOUT=both: split by layers over both cards (default) | one: R9700 alone, with the picture reader on the CPU
set -u
B=$(cd "$(dirname "$0")/.." && pwd); M=/mnt/fast/models/huihui-muse-glimmer-1.5; PORT=8099; H=http://127.0.0.1:$PORT
LAYOUT=${LAYOUT:-both}; CTX=${CTX:-262144}; O=$B/huihui-glimmer/run-$LAYOUT; mkdir -p "$O"
curl -sf -m3 http://127.0.0.1:8090/health >/dev/null && { echo "the router is up: not touching the cards"; exit 1; }
case $LAYOUT in
  one)  DEV=(-dev ROCm1 --no-mmproj-offload) ;;
  both) DEV=(-dev ROCm0,ROCm1 -sm layer) ;;
esac
~/llama.cpp/build/bin/llama-server -m $M/Huihui-Muse-Glimmer-1.5-30B-abliterated-UD-Q6_K_XL.gguf --mmproj $M/mmproj-Muse-Glimmer-1.5-30B-BF16.gguf \
  --model-draft $M/dflash-Muse-Glimmer-1.5-30B-Q4_K_M.gguf --spec-type draft-dflash2 --spec-draft-n-max 15 --load-mode dio -ngl 99 --fit off -c $CTX -np 1 -fa on --jinja \
  --temp 1.0 --top-p 0.95 --top-k 64 --chat-template-kwargs '{"reasoning_effort":"low"}' --alias huihui-glimmer --host 127.0.0.1 --port $PORT "${DEV[@]}" > "$O/server.log" 2>&1 & S=$!
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 3145728 )) && kill -9 $S; done ) & W=$!
trap 'kill $W $S 2>/dev/null; wait $S 2>/dev/null; echo "== stopped"' EXIT
for i in $(seq 600); do curl -sf -m2 $H/health >/dev/null && break; kill -0 $S 2>/dev/null || { echo "did not load"; tail -15 "$O/server.log"; exit 1; }; sleep 1; done
echo "== $LAYOUT, $CTX tokens, up after ${i}s; VRAM R9700 (07) / 9070 XT (03) MiB:" $(for c in 0000:07:00.0 0000:03:00.0; do echo "$c $(( $(cat /sys/bus/pci/devices/$c/mem_info_vram_used)/1048576 ))"; done)
python3 $B/radiance-q6/engine-bench.py --host $H --model huihui-glimmer --kwargs '{"reasoning_effort": "low"}' --tests ${TESTS:-decode,prefill,depth} --json "$O/speed.json" 2>&1 | tee "$O/speed.txt"
[[ -n ${SPEED_ONLY:-} ]] && exit
sed "s#http://127.0.0.1:8090#$H#" $B/glimmer-1.5/vision-tools.py > "$B/huihui-glimmer/.vt.py"; python3 "$B/huihui-glimmer/.vt.py" huihui-glimmer 2>&1 | tee "$O/vision-tools.txt"; rm -f "$B/huihui-glimmer/.vt.py"
python3 $B/huihui-glimmer/refusals-think.py $H huihui-glimmer "$O/refusals.json" 2>&1 | tee "$O/refusals.txt"
