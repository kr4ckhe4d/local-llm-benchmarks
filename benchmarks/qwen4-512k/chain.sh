#!/bin/bash
# after the checks (their PID as $1): the control for the write check, the speed comparison (the 8-bit one's 256K figures are of the same morning, ../qwen4-iq8r-speed/run-speed/preset-new), then mixed traffic
cd "$(dirname "$0")"; while kill -0 "$1" 2>/dev/null; do sleep 1; done
KEEP=1 CHECKS="write needle" DEPTHS=250000 ./run.sh checks iq6r-256k > run-control.log 2>&1
KEEP=1 ./run.sh speed iq6r-256k iq6r-512k huihui-256k huihui-512k iq8r-512k > run-speed.log 2>&1
MINUTES=10 KEEP=1 ./run.sh soak iq6r-512k > run-soak.log 2>&1
MINUTES=5 ./run.sh soak iq8r-512k huihui-512k >> run-soak.log 2>&1
