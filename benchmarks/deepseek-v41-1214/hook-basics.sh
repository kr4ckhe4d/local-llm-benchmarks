#!/usr/bin/env bash
# NAME PORT OUTDIR: speed, needle recall to ~245K, one agent-eval pilot task (tool calls through the harness).
B=$HOME/code/local-llm-benchmarks/benchmarks; H=http://127.0.0.1:$2; M=deepseek-v41
python3 $B/radiance-q6/engine-bench.py --host $H --model $M --tests decode,prefill,depth --runs 1 --depths 32768 --json $3/$1.json 2>&1 | grep -E '^(==|decode|prefill|depth|.*Error)'
python3 $B/radiance-long/needle.py --host $H --model $M --sizes ${SIZES:-30000,120000,245000} --effort none --json $3/$1-needle.json 2>&1 | tail -20
python3 $B/agent-eval/agent_eval.py run --host $H --model $M --label pilot-deepseek-v41 --repeats 1 --tasks notes-search-injection paginated-export 2>&1 | tail -12
