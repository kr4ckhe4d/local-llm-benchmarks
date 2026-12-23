#!/usr/bin/env bash
# NAME PORT OUTDIR: speed at the current RAM setting, then the agent-eval runs missing from results/deepseek-v41-1214-rad.
B=$HOME/code/local-llm-benchmarks/benchmarks; H=http://127.0.0.1:$2; M=deepseek-v41
python3 $B/radiance-q6/engine-bench.py --host $H --model $M --tests decode,prefill,depth --runs 1 --depths 32768 --json $3/$1.json 2>&1 | grep -E '^(==|decode|prefill|depth|.*Error)'
python3 $B/agent-eval/agent_eval.py run --host $H --model $M --label deepseek-v41-1214-rad --repeats 3 --resume > $3/agent-eval.log 2>&1; tail -32 $3/agent-eval.log
