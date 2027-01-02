#!/usr/bin/env bash
# chain1.sh DOWNLOAD_PID: when the download is done: checksums, the renamed view, router off, BF16 reference (make-ref.py), Grams (calib.sh). The router is started again at the end, whatever happens.
cd "$(dirname "$0")"; R=$HOME/code/local-llm-benchmarks/switch-model.sh; W=/mnt/fast/agnes
while kill -0 $1 2>/dev/null; do sleep 5; done; echo "== download over $(date +%T)"; tail -c 200 $W/logs/download.log
python3 verify.py Agnes-AI/Agnes-3.1-Flash $W/src || exit 1
python3 agnes_fixcfg.py $W/src $W/view || exit 1
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $R router nothink >/dev/null 2>&1; echo "== chain1 over $(date +%T)"' EXIT
$R stop >/dev/null; sleep 3
echo "== reference $(date +%T)"; ( . ./lib.sh; router_down; watchdog $N; serve "$D/bf16.yaml" $W/logs/bf16.log; python3 make-ref.py $PORT chat-ref-bf16.json; docker logs $N > $W/logs/bf16.log 2>&1 ) || exit 1
echo "== calibration $(date +%T)"; ./calib.sh
