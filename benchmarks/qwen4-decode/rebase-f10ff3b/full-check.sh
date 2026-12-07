#!/usr/bin/env bash
# qwen4-decode rebased onto f10ff3b6a: against the branch before (2cd5fabd6, /mnt/fast/q4dec-mix) and upstream f10ff3b6a
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode; O=$D/rebase-f10ff3b
mkdir -p $O /mnt/fast/tbo-full-raw
NEW=$HOME/llama.cpp-q4dec/build/bin; OLD=/mnt/fast/q4dec-mix/bin; UP=/mnt/fast/q8-ab/upstream/build/bin; K=/mnt/fast/kld-tmp/rb
$REPO/switch-model.sh stop >/dev/null; sleep 3
for b in new:$NEW up:$UP; do
  echo "#### test-backend-ops ${b%%:*} $(date -u +%T)"
  HIP_VISIBLE_DEVICES=1 ${b#*:}/test-backend-ops -b ROCm0 > /mnt/fast/tbo-full-raw/rb-${b%%:*}.log 2>&1
  sed 's/\x1b\[[0-9;]*m//g' /mnt/fast/tbo-full-raw/rb-${b%%:*}.log | grep -E "FAIL$|tests passed" | cut -c1-170
done
echo "#### KLD $(date -u +%T)"
RUNS="for ub in 1 3; do BIN=$OLD run 1 \$ub --kl-divergence-base $K-old-ub\$ub.kld; BIN=$OLD run 1 \$ub --kl-divergence-base $K-old-ub\$ub.kld --kl-divergence; BIN=$NEW run 1 \$ub --kl-divergence-base $K-old-ub\$ub.kld --kl-divergence; \
BIN=$UP run 1 \$ub --kl-divergence-base $K-up-ub\$ub.kld; BIN=$UP run 1 \$ub --kl-divergence-base $K-up-ub\$ub.kld --kl-divergence; BIN=$NEW run 1 \$ub --kl-divergence-base $K-up-ub\$ub.kld --kl-divergence; done; \
GGML_CUDA_RDNA4_OFF=all BIN=$NEW run 1 1 --kl-divergence-base $K-up-ub1.kld --kl-divergence" \
  GPUS=1 $D/kld.sh > $O/kld.log 2>&1
grep -E "^==|Mean PPL\(Q\)  |Mean +KLD|99.9%|Same top" $O/kld.log; rm -f $K-*.kld
echo "#### llama-bench A before, B rebased $(date -u +%T)"
A=$OLD B=$NEW GPUS=1 $D/abbin.sh > $O/ab-old.log 2>&1; grep -E "^==|pp3|tg256" $O/ab-old.log
echo "#### llama-bench A upstream f10ff3b6a, B rebased $(date -u +%T)"
A=$UP B=$NEW GPUS=1 $D/abbin.sh > $O/ab-up.log 2>&1; grep -E "^==|pp3|tg256" $O/ab-up.log
echo "#### MTP preset $(date -u +%T)"
ARMS="old:$OLD new:$NEW up:$UP old:$OLD new:$NEW up:$UP" $D/mtp.sh > $O/mtp.log 2>&1; grep -E "^==|mean over" $O/mtp.log
curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || (setsid nohup $REPO/switch-model.sh router nothink >/dev/null 2>&1 </dev/null &)
echo "#### all done $(date -u +%T)"
