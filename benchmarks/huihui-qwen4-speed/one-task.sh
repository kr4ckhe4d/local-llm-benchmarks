#!/bin/bash
# HOOK for ../agent-eval/run-radiance-preset.sh: one agent-eval task (TASK) RUNS times, thinking on, recorded as LABEL
B=$HOME/code/local-llm-benchmarks/benchmarks
python3 $B/agent-eval/agent_eval.py run --host http://127.0.0.1:$2 --model ${MODEL:-huihui-qwen4} --label $TLABEL --repeats ${RUNS:-10} --resume --think --max-tokens 32768 --tasks $TASK > $3/agent-eval.log 2>&1; tail -${RUNS:-10} $3/agent-eval.log
