#!/usr/bin/env bash
# hook-coding.sh LABEL PORT OUTDIR (from ../../agent-eval/run-radiance-preset.sh): agent-eval's 8 hardest tasks x3, thinking at xhigh, as the router's Glimmer was
# tested on 2026-12-24, but three tasks at a time to finish sooner: pass or fail compares with that run, the time a run takes does not.
A=$HOME/code/local-llm-benchmarks/benchmarks/agent-eval; L=${LABEL:-$1}
run() { python3 $A/agent_eval.py run --host http://127.0.0.1:$PORT --model "$MODEL" --label $L --repeats 3 --resume --think --max-tokens 32768 --effort xhigh --tasks "$@"; }
PORT=$2
run slow-dedupe click-func-type-message > $3/coding-1.log 2>&1 &
run sqlparse-begin-end-split tomlkit-inline-table-delete tomlkit-multiline-comment > $3/coding-2.log 2>&1 &
run tomlkit-sort-keys click-default-map-nargs markdown-uneven-backticks > $3/coding-3.log 2>&1 &
wait
# nothing left to run: writes the summary over all 24
run markdown-uneven-backticks slow-dedupe click-func-type-message click-default-map-nargs sqlparse-begin-end-split tomlkit-inline-table-delete tomlkit-multiline-comment tomlkit-sort-keys > $3/coding-all.log 2>&1
grep -h '^r[123] ' $3/coding-[123].log | sort; tail -14 $3/coding-all.log
