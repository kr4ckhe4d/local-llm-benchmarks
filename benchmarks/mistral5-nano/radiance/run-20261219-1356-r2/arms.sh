#!/bin/bash
ARMS="uneven-144-368 144,368 yes
uneven-176-336 176,336 yes
uneven-192-320 192,320 yes" OUT=/home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/run-20261219-1356-r2/a /home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/split-test.sh
ARMS="uneven-160-352-pool48 160,352 yes" POOL=49152 OUT=/home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/run-20261219-1356-r2/b /home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/split-test.sh
