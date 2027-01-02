#!/usr/bin/env bash
# chain3.sh: router off, Grams (calib.sh), the BF16 container deleted for room (chain2.sh makes it again in 90 s), 6-bit conversion, the n-gram table linked to Qwen4's copy, KLD. Router up again at the end.
cd "$(dirname "$0")"; R=$HOME/code/local-llm-benchmarks/switch-model.sh; W=/mnt/fast/agnes; F=/mnt/fast/radiance-models/agnes-flash/agnes-3.1-flash-iq6r.rad
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $R router nothink >/dev/null 2>&1; echo "== chain3 over $(date +%T)"' EXIT
$R stop >/dev/null; sleep 3
if (( $(find $W/calib -name '*.bin' | wc -l) < 12000 )); then ./calib.sh || { echo "FAILED: calibration"; exit 1; }; fi
[ -d $W/gram-trunk ] && mv $W/gram-trunk/*.bin $W/calib/ && rmdir $W/gram-trunk
n=$(find $W/calib -name '*.bin' | wc -l); (( n > 12000 )) || { echo "FAILED: only $n Gram files"; exit 1; }; echo "$n Gram files"; df -h /mnt/fast | tail -1
if [ ! -f $F ]; then rm -f $W/agnes-3.1-flash-bf16.rad; ./convert.sh > $W/logs/convert-iq6r.log 2>&1 || { echo "FAILED: conversion"; tail -20 $W/logs/convert-iq6r.log | cut -c1-400; exit 1; }; fi
grep -iE "missing|warn|no gram" $W/logs/convert-iq6r.log | sort | uniq -c | sort -rn | head -8 | cut -c1-300; ls -la $F
python3 ../qwen4-speed/link-table.py $F /mnt/fast/radiance-models/qwen4/qwen4-35b-a3b-iq6r-mtp-ple8.rad || { echo "FAILED: table link"; exit 1; }
./eval.sh kld
