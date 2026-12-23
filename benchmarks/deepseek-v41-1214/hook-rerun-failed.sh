#!/usr/bin/env bash
# NAME PORT OUTDIR: one new try at each run that failed among the first 40 (done at DDR5-5600, before the RAM fault was known).
# Kept apart from results/deepseek-v41-1214-rad: rerunning only failures can only raise a score.
B=$HOME/code/local-llm-benchmarks/benchmarks
python3 $B/agent-eval/agent_eval.py run --host http://127.0.0.1:$2 --model deepseek-v41 --label pilot-deepseek-v41-rerun-failed --repeats 1 \
  --tasks markdown-uneven-backticks tomlkit-inline-table-delete tomlkit-sort-keys slow-dedupe sqlparse-begin-end-split > $3/agent-eval.log 2>&1; tail -20 $3/agent-eval.log
