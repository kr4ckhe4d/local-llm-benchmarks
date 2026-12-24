#!/bin/bash
# the one task the new setup failed twice, ten more times on it and ten times on the setup served before: is it the new file, or the uncensoring?
cd "$(dirname "$0")" || exit 1; export TASK=click-func-type-message RUNS=10 HOOK=$PWD/one-task.sh
TLABEL=huihui-qwen4-35B-A3B-iq6r-clickfunc-think ./run.sh run-clickfunc iq6
TLABEL=huihui-qwen4-35B-A3B-iq8r-clickfunc-think ./run.sh run-clickfunc preset-20261224
