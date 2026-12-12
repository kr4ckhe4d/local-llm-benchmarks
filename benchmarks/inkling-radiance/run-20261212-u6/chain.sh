#!/usr/bin/env bash
# after convert-u6.sh: smoke, timing (u6-tp1 u6-tp1-nd u6-tp2), KLD (u6-tp1-nd) against chat-ref-bf16.json
cd /home/nipuna/code/local-llm-benchmarks/benchmarks/inkling-radiance
P=$(cat ~/.cache/convert-u6.pid); while kill -0 $P 2>/dev/null; do sleep 10; done
grep -q '^== exit 0' convert/convert-u6.log || { echo "conversion did not exit 0"; exit 1; }
OUT=/home/nipuna/code/local-llm-benchmarks/benchmarks/inkling-radiance/run-20261212-u6 SMOKE=1 ARMS=u6-tp1 ./compare.sh > /home/nipuna/code/local-llm-benchmarks/benchmarks/inkling-radiance/run-20261212-u6/smoke.log 2>&1
grep -q -- '-> .391' /home/nipuna/code/local-llm-benchmarks/benchmarks/inkling-radiance/run-20261212-u6/smoke.log || { echo "smoke failed"; exit 1; }
OUT=/home/nipuna/code/local-llm-benchmarks/benchmarks/inkling-radiance/run-20261212-u6 ARMS='u6-tp1 u6-tp1-nd u6-tp2' ./compare.sh > /home/nipuna/code/local-llm-benchmarks/benchmarks/inkling-radiance/run-20261212-u6/compare.log 2>&1
OUT=/home/nipuna/code/local-llm-benchmarks/benchmarks/inkling-radiance/run-20261212-u6 KLD_REF=/home/nipuna/code/local-llm-benchmarks/benchmarks/inkling-radiance/chat-ref-bf16.json ARMS=u6-tp1-nd ./compare.sh > /home/nipuna/code/local-llm-benchmarks/benchmarks/inkling-radiance/run-20261212-u6/quality.log 2>&1
echo chain done
