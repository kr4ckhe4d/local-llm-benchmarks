#!/usr/bin/env bash
python3 "$HOME/code/local-llm-benchmarks/benchmarks/deepseek-v41-1214/cache-ab.py" http://127.0.0.1:$2 deepseek-v41 $3/$1.json
