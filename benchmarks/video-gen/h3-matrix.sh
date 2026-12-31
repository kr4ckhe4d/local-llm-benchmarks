#!/usr/bin/env bash
# Times the H3 clips one after another, then puts the router back, whatever happens. ComfyUI must be up (comfy.sh up).
cd "$(dirname "$(readlink -f "$0")")"; O=results/h3-r9700.jsonl
trap './comfy.sh logs 400 > results/comfyui.log 2>&1; ./comfy.sh down; ../../switch-model.sh start; echo FINISHED' EXIT
H=$(for h in /sys/class/hwmon/hwmon*; do if [[ $(cat $h/device/device 2>/dev/null) == 0x7551 ]]; then echo $h; fi; done | head -1)
( while sleep 2; do echo "$(date +%s),$(($(cat $H/power1_average)/1000000)),$(($(cat $H/temp2_input)/1000)),$(($(cat $H/temp3_input)/1000)),$(free -m | awk '/Mem/{print $7}')"; done > results/sensors.csv ) & S=$!
run(){ echo "$(date +%s) start $*" >> results/times.log; timeout 1500 docker exec comfyui python /bench/h3-bench.py "$@" | tee -a $O; }
run dog 864x480 8 1;  run dog 864x480 8 2; run dialogue 864x480 8 1; run chase 864x480 8 1
run dog 1344x768 8 1; run dialogue 1344x768 8 1; run chase 1344x768 8 1
run dialogue 864x480 20 1; run dialogue 1344x768 20 1
run dog 1344x768 8 1 10
kill $S
