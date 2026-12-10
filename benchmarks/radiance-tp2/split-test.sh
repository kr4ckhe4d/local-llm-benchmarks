#!/usr/bin/env bash
# The fork's ngram-split build (kr4ckhe4d/radiance, branch ngram-split): the n-gram table's pinned copy split
# between the R9700's VRAM (--ngram-vram-mib) and pinned RAM, against the same build reading the table from the
# NVMe copy (the router's setting). Speed with tp2.sh's tests, then each arm scored with chat-kld.py against the
# Q8_0 chat reference from ../qwen4-q6-quality, as a check that the split reads the same table.
set -u
D=$HOME/code/local-llm-benchmarks/benchmarks/radiance-tp2; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)-split}; mkdir -p $O
export IMAGE=${IMAGE:-radiance:ngram}
VMIB=${VMIB:-15360}
ARMS="tp2-fork-nvme 0,1 2 - host-pool-mib=6656,ngram-placement=disk=/mnt/fast/radiance-ngram
tp2-split 0,1 2 - host-pool-mib=6656,ngram-placement=ram,ngram-vram-mib=$VMIB"
echo "== image $IMAGE ($(docker image inspect -f '{{index .Config.Labels "org.opencontainers.image.revision"}}' $IMAGE)), ngram-vram-mib $VMIB"
ARMS="$ARMS" OUT=$O $D/tp2.sh
ARMS="$ARMS" KLD_REF=$D/../qwen4-q6-quality/ref-q8_0.json OUT=$O/kld $D/tp2.sh
echo "== split against the fork's NVMe arm (same build)"
python3 $D/../chat-kld.py cmp $O/kld/kld-tp2-fork-nvme.json $O/kld/kld-tp2-split.json
echo "== all done"
