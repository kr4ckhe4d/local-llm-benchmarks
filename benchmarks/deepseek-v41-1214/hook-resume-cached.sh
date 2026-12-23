#!/usr/bin/env bash
# NAME PORT OUTDIR: the missing agent-eval runs, prefix resume on (checked by ab-run.sh: 36 of 36 answers identical).
B=$HOME/code/local-llm-benchmarks/benchmarks
python3 $B/agent-eval/agent_eval.py run --host http://127.0.0.1:$2 --model deepseek-v41 --label deepseek-v41-1214-rad --repeats 3 --resume > $3/agent-eval.log 2>&1; tail -32 $3/agent-eval.log
