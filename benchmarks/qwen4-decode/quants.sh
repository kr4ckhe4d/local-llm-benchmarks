#!/usr/bin/env bash
# Upstream against the qwen4-decode branch on other unsloth quants of Qwen4-35B-A3B, one quant at a time (the disk holds
# one): download, llama-bench A/B on the R9700 (abbin.sh), the MTP router preset on both cards (mtp.sh), a launch trace
# of one decode token, KLD of the branch against upstream at -ub 1 and -ub 3, then delete the quant unless it is in KEEP.
#   QUANTS="UD-Q4_K_XL UD-Q5_K_XL" setsid nohup benchmarks/qwen4-decode/quants.sh > benchmarks/qwen4-decode/quants/run.log 2>&1 &
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/qwen4-decode; OUT=$D/quants
UP=${UP:-/mnt/fast/q8-ab/upstream/build/bin}           # upstream 56354d960
BR=${BR:-$HOME/llama.cpp-q4dec/build/bin}              # qwen4-decode
MD=/mnt/fast/models/Qwen4-35B-A3B
mkdir -p $OUT /mnt/fast/kld-tmp
echo "upstream $(git -C $UP/../.. rev-parse --short HEAD), branch $(git -C $BR/../.. rev-parse --short HEAD)"
for q in ${QUANTS:?}; do
  echo "#### $q $(date -u +%T)"
  if ! ls $MD/$q/*.gguf >/dev/null 2>&1; then
    hf download unsloth/Qwen4-35B-A3B-GGUF --include "$q/*" --local-dir $MD > $OUT/download-$q.log 2>&1 || { echo "download failed"; continue; }
  fi
  M=$(ls $MD/$q/*.gguf | grep -v mmproj | head -1)
  echo "model $M ($(du -sh $MD/$q | cut -f1)) $(date -u +%T)"

  echo "== llama-bench, R9700: A upstream, B branch $(date -u +%T)"
  A=$UP B=$BR MODEL=$M GPUS=1 $D/abbin.sh > $OUT/ab-$q.log 2>&1
  grep -E "^==|pp3|tg256" $OUT/ab-$q.log

  echo "== MTP preset, both cards $(date -u +%T)"
  MODEL=$M ARMS="up:$UP new:$BR up:$UP new:$BR" $D/mtp.sh > $OUT/mtp-$q.log 2>&1
  grep -E "^==|mean over" $OUT/mtp-$q.log

  echo "== launches, a 1-token and a 3-token pass (50 each), R9700 $(date -u +%T)"
  $REPO/switch-model.sh stop >/dev/null; sleep 3
  for p in 1 3; do for b in up:$UP br:$BR; do
    echo "-- ${b%%:*} -p $p"
    HIP_VISIBLE_DEVICES=1 LD_PRELOAD="/opt/rocm/lib/libamdhip64.so $D/libktrace.so" KTRACE_DIV=50 LD_LIBRARY_PATH=${b#*:} \
      ${b#*:}/llama-bench -m $M -lm dio -lzm on -ngl 99 -ot per_layer_token_embd=CPU -fa 1 -p $p -n 0 -r 50 --no-warmup -o md 2>&1 \
      | grep -vE "^(ggml|llama|load|print_info|model|\.|\|)"
  done; done > $OUT/trace-$q.log 2>&1
  grep -E "^--|dispatches" $OUT/trace-$q.log

  echo "== KLD branch vs upstream, 512 x 8 $(date -u +%T)"
  K=/mnt/fast/kld-tmp/quant-up
  RUNS="BIN=$UP run 1 1 --kl-divergence-base $K-ub1.kld; BIN=$BR run 1 1 --kl-divergence-base $K-ub1.kld --kl-divergence; \
BIN=$UP run 1 3 --kl-divergence-base $K-ub3.kld; BIN=$BR run 1 3 --kl-divergence-base $K-ub3.kld --kl-divergence" \
    MODEL=$M GPUS=1 $D/kld.sh > $OUT/kld-$q.log 2>&1
  grep -E "^==|Mean +KLD|Same top|Mean PPL\(Q\)  " $OUT/kld-$q.log
  rm -f $K-ub1.kld $K-ub3.kld

  if [[ " ${KEEP:-} " != *" $q "* ]]; then rm -rf "$MD/$q"; echo "deleted $q"; fi
done
echo "#### all done $(date -u +%T)"
