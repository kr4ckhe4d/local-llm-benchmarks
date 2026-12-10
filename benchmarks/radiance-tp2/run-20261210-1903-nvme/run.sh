#!/usr/bin/env bash
cd /home/nipuna/code/local-llm-benchmarks/benchmarks/radiance-tp2
ARMS="tp2-nvme 0,1 2 - host-pool-mib=6656,ngram-placement=disk=/mnt/fast/radiance-ngram
tp1-nvme 1 1 - ngram-placement=disk=/mnt/fast/radiance-ngram" OUT=/home/nipuna/code/local-llm-benchmarks/benchmarks/radiance-tp2/run-20261210-1903-nvme ./tp2.sh
ARMS="tp2-nvme 0,1 2 - host-pool-mib=6656,ngram-placement=disk=/mnt/fast/radiance-ngram
tp1-nvme 1 1 - ngram-placement=disk=/mnt/fast/radiance-ngram" TESTS=prefill,depth DEPTHS=65536,126976 OUT=/home/nipuna/code/local-llm-benchmarks/benchmarks/radiance-tp2/run-20261210-1903-nvme/long ./tp2.sh
echo "== all done"
