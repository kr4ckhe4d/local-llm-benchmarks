#!/usr/bin/env bash
# ROCm 7.2.4 -> 10.2 (Arch hip-runtime-amd 10.2-1) and the fork rebased onto upstream cbd157412, 2026-12-12.
# OLD = ~/llama.cpp-q4dec/build/bin (qwen4-decode before the rebase, compiled with ROCm 7.2.4, run on 10.2's runtime)
# NEW = ~/llama.cpp/build/bin (router after the rebase, compiled with 10.2). R9700 alone (ROCm device 1).
# 1. test-backend-ops on NEW
# 2. the 10.1 crash check: 5 llama-bench loads in a row per served llama.cpp model, NEW; one with OLD for speed
# 3. KLD NEW vs OLD (wikitext-2, -c 512, 8 chunks) at -ub 1 and -ub 512: Inkling Q8 and huihui Qwen3.8 Q6
# Stops the router, restarts it on exit (kld.sh does too).
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/rocm-10.2; OUT=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $OUT
OLD=${OLD:-$HOME/llama.cpp-q4dec/build/bin}; NEW=${NEW:-$HOME/llama.cpp/build/bin}
INK=$HOME/llama.cpp/models/Inkling-2-Mini/Inkling-2-Mini-UD-Q8_K_XL.gguf
# INK and HUI were deleted 2026-12-11 / 2026-12-12 (both models moved to Radiance): download them before a rerun
HUI=$HOME/llama.cpp/models/Huihui-Qwen3.8-27B-abliterated-UD-Q6_K_XL.gguf
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
{ pacman -Q rocm-core hip-runtime-amd rocblas hipblaslt rocm-llvm; git -C ~/llama.cpp log -1 --format='NEW %h %s'; git -C ~/llama.cpp-q4dec log -1 --format='OLD %h %s'; } > $OUT/versions.txt

echo "#### test-backend-ops NEW $(date -u +%T)"
HIP_VISIBLE_DEVICES=1 $NEW/test-backend-ops -b ROCm0 > /mnt/fast/tbo-full-raw/rocm102-$(date +%Y%m%d).log 2>&1; echo "exit $?" >> /mnt/fast/tbo-full-raw/rocm102-$(date +%Y%m%d).log
sed "s/\x1b\[[0-9;]*m//g" /mnt/fast/tbo-full-raw/rocm102-$(date +%Y%m%d).log | grep -E "FAIL$|tests passed|^exit" > $OUT/tbo.log
grep -E "tests passed|^exit" $OUT/tbo.log; grep -E "FAIL$" $OUT/tbo.log | grep -vE "Backend|^FAIL" | cut -c1-200 | head -20

bench() {  # label bin model n
  local l=$1 b=$2 m=$3
  HIP_VISIBLE_DEVICES=1 LD_LIBRARY_PATH=$b $b/llama-bench -m $m -lm dio -ngl 99 -fa 1 -p 512 -n 64 -r 1 -o md 2>&1 | tee -a $OUT/bench-raw.log \
    | grep -E "^\| .*(pp512|tg64)" | sed "s/^/$l /" | cut -c1-200
  echo "$l exit ${PIPESTATUS[0]}"
}
for m in INK HUI; do
  echo "#### loads $m $(date -u +%T)"
  bench "$m OLD" $OLD ${!m}
  for i in 1 2 3 4 5; do bench "$m NEW#$i" $NEW ${!m}; done
done 2>&1 | tee $OUT/loads.log
grep -c -i -E 'segmentation|core dumped|exit [1-9]' $OUT/loads.log | sed 's/^/crash-like lines: /'

echo "#### KLD NEW vs OLD $(date -u +%T)"
K=/mnt/fast/kld-tmp/r102; mkdir -p /mnt/fast/kld-tmp
for m in INK HUI; do
  MODEL=${!m} RUNS="for ub in 1 512; do BIN=$OLD run 1 \$ub --kl-divergence-base $K-$m-ub\$ub.kld; BIN=$NEW run 1 \$ub --kl-divergence-base $K-$m-ub\$ub.kld --kl-divergence; done" \
    GPUS=1 $REPO/benchmarks/qwen4-decode/kld.sh > $OUT/kld-$m.log 2>&1
  grep -E "^==|Mean PPL\(Q\)  |Mean +KLD|Same top" $OUT/kld-$m.log
done
rm -f $K-*.kld
