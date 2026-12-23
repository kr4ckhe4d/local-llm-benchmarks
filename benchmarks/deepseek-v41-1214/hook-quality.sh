#!/usr/bin/env bash
# NAME PORT OUTDIR: one-shot code quality, then agent-eval (21 tasks x 3, thinking off, server sampling: temp 1.0,
# top-p 0.95, top-k 20), the settings of the Qwen4 Q6 row in agent-eval.md.
B=$HOME/code/local-llm-benchmarks/benchmarks; H=http://127.0.0.1:$2; M=deepseek-v41
python3 $B/code-quality-test.py --host $H --model $M --label "DeepSeek-V4.1-Flash-1214 1.83bpw, thinking off" > $3/code-quality.txt 2>&1; tail -12 $3/code-quality.txt
python3 $B/agent-eval/agent_eval.py run --host $H --model $M --label deepseek-v41-1214-rad --repeats 3 > $3/agent-eval.log 2>&1; tail -30 $3/agent-eval.log
