#!/usr/bin/env bash
# NAME PORT OUTDIR: thinking on (template default effort, "high" = 75), the 8 tasks that DeepSeek or Qwen4 failed at least once
# with thinking off, x3. Reasoning is sent back each turn; 32K tokens a turn. EFFORT=LEVEL in the environment names an effort, REPEATS=N fewer runs of each.
B=$HOME/code/local-llm-benchmarks/benchmarks
python3 $B/agent-eval/agent_eval.py run --host http://127.0.0.1:$2 --model ${MODEL:-deepseek-v41} --label ${LABEL:-deepseek-v41-1214-rad-think} --repeats ${REPEATS:-3} --resume --think --max-tokens 32768 ${EFFORT:+--effort "$EFFORT"} \
  --tasks markdown-uneven-backticks slow-dedupe click-func-type-message click-default-map-nargs sqlparse-begin-end-split tomlkit-inline-table-delete tomlkit-multiline-comment tomlkit-sort-keys \
  > $3/agent-eval.log 2>&1; tail -20 $3/agent-eval.log
