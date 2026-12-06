#!/usr/bin/env bash
# Kernel profile of llama.cpp Qwen4-35B-A3B UD-Q6_K_XL decode (no draft) on the R9700 alone.
#   setsid nohup benchmarks/qwen4-decode/profile.sh [bin-dir] [tag] > benchmarks/qwen4-decode/profile-<tag>.log 2>&1 &
# 1) llama-bench tg256 plain, 2) the same under the LD_PRELOAD roctracer tool (per-kernel GPU time / token).
# The router is stopped while it runs and restarted at the end (EXIT trap).
set -u
REPO=$HOME/code/local-llm-benchmarks
BIN=${1:-$HOME/llama.cpp/build/bin}; TAG=${2:-base}
KT=${KTRACE_LIB:-$HOME/code/local-llm-benchmarks/benchmarks/qwen4-decode/libktrace.so}
M=$HOME/llama.cpp/models/Qwen4-35B-A3B/UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf
N=${N:-256}
ARGS=(-m $M -lm dio -lzm on -ngl 99 -ot per_layer_token_embd=CPU -fa 1 -ctk f16 -ctv f16 -p 0 -n $N -r ${R:-3})
export HIP_VISIBLE_DEVICES=1
# --load-mode dio + --lazy-mode on as the router preset: with mmap the 30 GB of weights thrash the page cache on this
# 30 GiB box (first try, 2026-12-06: 10 min at 3% GPU). Watchdog kills llama-bench if MemAvailable < 6 GiB.
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); (( a < 6291456 )) && { echo "MemAvailable ${a}kB, killing"; pkill -9 -x llama-bench; }; done ) & MW=$!
trap 'kill $MW 2>/dev/null; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
(cd $(dirname $BIN)/.. && git log -1 --format='llama.cpp %h %s' | cut -c1-90)
echo "== llama-bench tg$N ($TAG)"; $BIN/llama-bench "${ARGS[@]}" -o md 2>&1 | grep -E "^\|"
echo "== ktrace tg$N, one run, no warmup ($TAG)"
LD_PRELOAD="/opt/rocm/lib/libamdhip64.so $KT" KTRACE_DIV=$N $BIN/llama-bench "${ARGS[@]}" -r 1 --no-warmup -o md 2>&1 | grep -vE "^(ggml|llama|load|print_info|model|\.)" | head -70
