#!/usr/bin/env bash
# Step 28: build the branch with several RDNA4 block shapes at 2-4 columns (warps x rows), each bin dir copied to
# /mnt/fast/q4dec-var/w<W>r<R>. Restores the defaults (4 warps, 2 rows) at the end.
#   benchmarks/qwen4-decode/step28/build-variants.sh 4x2 4x1 4x4 8x1 8x2
set -uo pipefail
SRC=$HOME/llama.cpp-q4dec; F=$SRC/ggml/src/ggml-cuda/mmvq.cu; V=/mnt/fast/q4dec-var
mkdir -p $V
setdef() { sed -i -E "s/^#define GGML_RDNA4_MC_WARPS [0-9]+$/#define GGML_RDNA4_MC_WARPS $1/; s/^#define GGML_RDNA4_MC_ROWS [0-9]+$/#define GGML_RDNA4_MC_ROWS $2/" $F
          grep -q "^#define GGML_RDNA4_MC_WARPS $1$" $F && grep -q "^#define GGML_RDNA4_MC_ROWS $2$" $F; }
trap 'setdef 4 2' EXIT
for wr in "$@"; do
  w=${wr%x*}; r=${wr#*x}
  setdef $w $r || { echo "setdef $w $r failed"; exit 1; }
  if ! cmake --build $SRC/build -j16 --target llama-bench llama-server llama-perplexity test-backend-ops > $V/build-w${w}r${r}.log 2>&1; then
    echo "w${w}r${r}: build FAILED"; grep -m3 "error:" $V/build-w${w}r${r}.log; continue
  fi
  rm -rf $V/w${w}r${r}; cp -a $SRC/build/bin $V/w${w}r${r}
  echo "built w${w}r${r} $(date +%T) $(md5sum < $V/w${w}r${r}/libggml-hip.so.1.2.0 | cut -c1-10)"
done
