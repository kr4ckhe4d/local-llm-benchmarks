#!/bin/bash
# everything for the 1M window in one go: checks, speed, mixed traffic; the router comes back at the end
cd "$(dirname "$0")"; trap '"$HOME/llama.cpp/switch-model.sh" router > /tmp/switch-back.log 2>&1; echo "router back $(date +%T)"' EXIT
KEEP=1 ./run.sh checks iq6r-1m > run-checks.log 2>&1
KEEP=1 ./run.sh speed iq6r-1m > run-speed.log 2>&1
MINUTES=5 KEEP=1 ./run.sh soak iq6r-1m > run-soak.log 2>&1
