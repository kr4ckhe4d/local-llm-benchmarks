#!/bin/bash
ARMS="even - no
uneven-160-352 160,352 yes" POOL=49152 MTP=0 HOOK=/home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/check-hook.sh OUT=/home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/run-20261219-1400-check/greedy /home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/split-test.sh
ARMS="uneven-160-352-mtp2 160,352 yes" POOL=49152 MTP=2 NEEDLE=1 HOOK=/home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/check-hook.sh OUT=/home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/run-20261219-1400-check/needle /home/nipuna/code/local-llm-benchmarks/benchmarks/mistral5-nano/radiance/split-test.sh
