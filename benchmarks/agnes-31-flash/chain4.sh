#!/usr/bin/env bash
# chain4.sh CHAIN3_PID: after chain3.sh, if the KLD is normal (mean below 0.06; Qwen4's 6-bit file has 0.028): speed, picture and tools, recall, then the 63 coding runs. Router up at the end.
cd "$(dirname "$0")"; R=$HOME/code/local-llm-benchmarks/switch-model.sh
while kill -0 $1 2>/dev/null; do sleep 2; done
k=$(python3 ../chat-kld.py cmp chat-ref-bf16.json run/kld-agnes-flash.json | tee run/kld.txt | awk '/mean KLD/{print $6}'); echo "mean KLD ${k:-none}"
awk -v k="${k:-9}" 'BEGIN{exit !(k+0 < 0.06 && k+0 > 0)}' || { echo "FAILED: KLD not normal, tests not started"; echo "== chain4 over"; exit 1; }
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $R router nothink >/dev/null 2>&1; echo "== chain4 over $(date +%T)"' EXIT
$R stop >/dev/null; sleep 3
./eval.sh bench vision needle; sleep 5
./eval.sh coding
