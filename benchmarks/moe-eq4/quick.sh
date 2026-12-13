#!/usr/bin/env bash
# Qwen4-35B-A3B UD-IQ4_XS, MoE expert count k and Eq. 4 (arXiv:2612.13386), llama.cpp build-eq4.
# 1. KLD and PPL of each arm against stock k=8 on wikitext-2 (k=8 + Eq. 4 must give KLD 0: identity check).
# 2. Decode speed per arm at 1, 8 and 32 parallel sequences (llama-batched-bench).
# Stops the router; restores it (thinking off) on exit.
set -u
O=$HOME/code/local-llm-benchmarks/benchmarks/moe-eq4; cd $O
BIN=$HOME/llama.cpp/build-eq4/bin
M=$HOME/photon-work/qwen4/Qwen4-35B-A3B-UD-IQ4_XS.gguf
CORPUS=$HOME/llama.cpp/kld/wikitext-2-raw/wiki.test.raw
COMMON=(-m "$M" --load-mode dio --lazy-mode on -ot per_layer_token_embd=CPU -ngl all --fit off -fa on)
KV=qwen4exp.expert_used_count
trap 'curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $HOME/code/local-llm-benchmarks/switch-model.sh router nothink >/dev/null 2>&1' EXIT
$HOME/code/local-llm-benchmarks/switch-model.sh stop >/dev/null; sleep 3

# arm: name k norm_k (0 = stock renormalisation over the k chosen experts)
ARMS=("k8 8 0" "k8eq4 8 8" "k16 16 0" "k16eq4 16 8" "k12eq4 12 8" "k4 4 0" "k4eq4 4 8")
HDR="# commit $(git -C $HOME/llama.cpp rev-parse --short HEAD) + Eq. 4 switch (uncommitted), $(date -Iseconds)"

mkdir -p kld bench
BASE=$HOME/.cache/eq4-data/k8.base  # 12 GB, kept out of the repo
if [[ ! -s $BASE ]]; then
  $BIN/llama-perplexity "${COMMON[@]}" -f $CORPUS -c 512 --chunks 100 --kl-divergence-base $BASE > $BASE.log 2>&1
fi
for a in "${ARMS[@]}"; do
  read -r name k nk <<<"$a"
  [[ $name == k8 ]] && continue
  [[ -s kld/$name.txt ]] && continue
  { echo "$HDR"; echo "# arm $name: k=$k LLAMA_MOE_NORM_K=$nk"; } > kld/$name.txt
  env LLAMA_MOE_NORM_K=$nk $BIN/llama-perplexity "${COMMON[@]}" --override-kv $KV=int:$k -f $CORPUS -c 512 --chunks 100 \
      --kl-divergence-base $BASE --kl-divergence >> kld/$name.txt 2>&1
  echo "== kld $name"; grep -E "Mean PPL\(Q\)|Mean    KLD|Same top p" kld/$name.txt
done

for a in "k8 8 0" "k16 16 0" "k16eq4 16 8" "k4eq4 4 8"; do
  read -r name k nk <<<"$a"
  [[ -s bench/$name.txt ]] && continue
  { echo "$HDR"; echo "# arm $name: k=$k LLAMA_MOE_NORM_K=$nk"; } > bench/$name.txt
  env LLAMA_MOE_NORM_K=$nk $BIN/llama-batched-bench "${COMMON[@]}" --override-kv $KV=int:$k -c 40960 -b 2048 -ub 512 \
      -npp 512 -ntg 128 -npl 1,8,32 >> bench/$name.txt 2>&1
  echo "== bench $name"; grep -E "^\|\s+[0-9]" bench/$name.txt
done
echo "== done $(date -u +%T)"
