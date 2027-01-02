#!/usr/bin/env bash
# eval.sh STEP...: measure the 6-bit Agnes 3.1 Flash as it would be served (iq6r.yaml, both cards). The router must be down.
#   kld    against the BF16 reference (make-ref.py)     bench  the standard speed test, thinking off     vision  a probe image and tool calls
#   needle five facts at 120K and 245K tokens           coding agent-eval, 21 tasks x 3, thinking off, the settings of the Qwen4 row in agent-eval.md
#   harness 8 small tasks in the DeepSeek harness, both tool-call modes, twice (harness.py)
set -u; . "$(dirname "$0")/lib.sh"; router_down; O=$D/run; mkdir -p $O; B=$D/..; watchdog $N; ENVV="-e RADIANCE_HC_QUANT_E4M3=1" serve "$D/iq6r.yaml" $O/server.log
M=agnes-flash-iq6r
for s in "$@"; do echo "== $s $(date +%T)"; case $s in
  coding) python3 $B/agent-eval/agent_eval.py run --host http://127.0.0.1:$PORT --model $M --label agnes-3.1-flash-iq6r --repeats 3 --resume > $O/agent-eval.log 2>&1; tail -30 $O/agent-eval.log ;;
  harness) for i in 1 2; do python3 $D/harness.py http://127.0.0.1:$PORT $M agnes 2>&1; done ;;
  *) CHECKS=$s MODEL=$M REF=$D/chat-ref-bf16.json $B/qwen4-speed/check-hooks.sh agnes-flash $PORT $O ;;
esac; docker logs $N > $O/server.log 2>&1; done; echo "== done $(date +%T); $(mem)"
