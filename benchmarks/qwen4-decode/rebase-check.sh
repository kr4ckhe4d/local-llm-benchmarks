#!/usr/bin/env bash
# Quick check of a rebased qwen4-decode build against the build before the rebase (~15 min, R9700 alone).
# Usage: OLD=<bin dir before> NEW=<bin dir after> [OUT=<log dir>] rebase-check.sh
# 1. the full test-backend-ops suite on NEW; failures outside KNOWN are printed as NEW FAILURE
# 2. kernel launches of a 1-token and a 3-token pass, OLD vs NEW (equal = every fusion still fires)
# 3. KLD of NEW against OLD at -ub 1 and -ub 3 (expected: Mean KLD 0.000000, same top p 100%)
# A NEW FAILURE, a launch count that moved or a KLD above 0 is the cue for the full set: the suite on upstream too,
# llama-bench A/B (abbin.sh) and the MTP preset (mtp.sh), as in rebase-f10ff3b/. After the router moves, run
# thinking-check.py and throughput-test.py as usual.
set -u
: "${OLD:?OLD=<bin dir before the rebase>}" "${NEW:?NEW=<bin dir after>}"
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode
OUT=${OUT:-$D/rebase-$(date +%Y%m%d)}; mkdir -p $OUT /mnt/fast/tbo-full-raw /mnt/fast/kld-tmp
# MODEL overrides the model. No Qwen GGUF is on the PC since 2026-12-12 (Qwen4 GGUF deleted 2026-12-11, huihui
# Qwen3.8 UD-Q6_K_XL 2026-12-12, when huihui moved to Radiance): download one first, e.g.
# hf download huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf, and pass MODEL=.
M=${MODEL:-$HOME/llama.cpp/models/Qwen4-35B-A3B/UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf}
K=/mnt/fast/kld-tmp/rc
# failures that upstream has as well, or known flaky outside Qwen4 (see qwen4-llama-decode.md)
KNOWN='MUL_MAT\(type_a=f16,type_b=f32,m=16,n=2105344|CTRL_BATCH\(n_ctrl=3,n_embd=2304'

$REPO/switch-model.sh stop >/dev/null; sleep 3

echo "#### test-backend-ops, NEW $(date -u +%T)"
HIP_VISIBLE_DEVICES=1 $NEW/test-backend-ops -b ROCm0 > /mnt/fast/tbo-full-raw/rc-new.log 2>&1
sed 's/\x1b\[[0-9;]*m//g' /mnt/fast/tbo-full-raw/rc-new.log | grep -E "FAIL$|tests passed" > $OUT/tbo.log
grep "tests passed" $OUT/tbo.log
grep -E "FAIL$" $OUT/tbo.log | grep -vE "Backend|^FAIL" | grep -vE "$KNOWN" | sed 's/^/NEW FAILURE: /' | cut -c1-200

echo "#### launches $(date -u +%T)"
for p in 1 3; do for b in old:$OLD new:$NEW; do
  echo "-- ${b%%:*} -p $p"
  HIP_VISIBLE_DEVICES=1 LD_PRELOAD="/opt/rocm/lib/libamdhip64.so $D/libktrace.so" KTRACE_DIV=50 LD_LIBRARY_PATH=${b#*:} \
    ${b#*:}/llama-bench -m $M -lm dio -lzm on -ngl 99 -ot per_layer_token_embd=CPU -fa 1 -p $p -n 0 -r 50 --no-warmup -o md 2>&1 \
    | grep -E "dispatches"
done; done > $OUT/launches.log 2>&1
cat $OUT/launches.log

echo "#### KLD NEW vs OLD $(date -u +%T)"
# kld.sh restarts the router when it exits
RUNS="for ub in 1 3; do BIN=$OLD run 1 \$ub --kl-divergence-base $K-ub\$ub.kld; BIN=$NEW run 1 \$ub --kl-divergence-base $K-ub\$ub.kld --kl-divergence; done" \
  GPUS=1 $D/kld.sh > $OUT/kld.log 2>&1
grep -E "^==|Mean PPL\(Q\)  |Mean +KLD|Same top" $OUT/kld.log; rm -f $K-*.kld
echo "#### done $(date -u +%T)"
