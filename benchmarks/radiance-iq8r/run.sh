#!/usr/bin/env bash
# IQ8R on both cards with the n-gram table on the NVMe (a hard link to the IQ6R's identical copy), speed then
# quality against the Qwen4 BF16 chat reference (../qwen4-q6-quality/chat-ref-bf16.json, top-20).
D="$(cd "$(dirname "$0")" && pwd)"; source $D/env.sh; O=$D/run-$(date +%Y%m%d-%H%M)-nvme
A="tp2-nvme 0,1 2 - host-pool-mib=11264,ngram-placement=disk=/mnt/fast/radiance-ngram"
ARMS="$A" OUT=$O $D/../radiance-tp2/tp2.sh
ARMS="$A" OUT=$O/kld KLD_REF=$D/../qwen4-q6-quality/chat-ref-bf16.json $D/../radiance-tp2/tp2.sh
