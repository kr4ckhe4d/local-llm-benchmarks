#!/usr/bin/env bash
# chain2.sh: router off, BF16 container (118 GiB), BF16 reference (make-ref.py), Grams (calib.sh). Ends with the router up again.
cd "$(dirname "$0")"; R=$HOME/code/local-llm-benchmarks/switch-model.sh; W=/mnt/fast/agnes; F=$W/agnes-3.1-flash-bf16.rad
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $R router nothink >/dev/null 2>&1; echo "== chain2 over $(date +%T)"' EXIT
$R stop >/dev/null; sleep 3
[ -f $F ] || ( . ./lib.sh; echo "== bf16 container $(date +%T)"; watchdog rad-convert
  docker run --rm --name rad-convert -u $(id -u):$(id -g) -v $W:$W --entrypoint /opt/radiance/bin/rad-convert $IMG $W/view -o $F.part --max-ctx 16384 > $W/logs/convert-bf16.log 2>&1 && mv $F.part $F ) || { echo "FAILED: bf16 container"; tail -20 $W/logs/convert-bf16.log | cut -c1-400; rm -f $F.part; exit 1; }
ls -la $F; df -h /mnt/fast | tail -1
if [ ! -f chat-ref-bf16.json ]; then echo "== reference $(date +%T)"; ( . ./lib.sh; router_down; watchdog $N; serve "$D/bf16.yaml" $W/logs/bf16.log; python3 make-ref.py $PORT chat-ref-bf16.json; r=$?; docker logs $N > $W/logs/bf16.log 2>&1; exit $r ) || { echo "FAILED: reference"; exit 1; }; fi
echo "== calibration $(date +%T)"; ./calib.sh
