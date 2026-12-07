#!/usr/bin/env bash
# Qwen4-35B-A3B decode on one Radeon AI PRO R9700: upstream llama.cpp against the qwen4-decode branch.
# Builds both (HIP, gfx1201, llama-bench only), then runs the same llama-bench line on each, alternating, and prints a
# summary to paste back. Write-up: https://covfefe.au/doc/qwen4-llama-decode/
#
#   ./r9700-ab.sh /path/to/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf [workdir]
#
# GPU=<n>     HIP device of the R9700 if there is more than one card (sets HIP_VISIBLE_DEVICES)
# REPS=<n>    llama-bench repetitions per run (default 5); each build runs twice
# LM=<mode>   llama-bench --load-mode (default dio; try mmap if dio fails on your filesystem)
set -euo pipefail

MODEL=${1:?usage: r9700-ab.sh <model.gguf> [workdir]}
WORK=${2:-$PWD/qwen4-r9700-ab}
REPO=https://github.com/kr4ckhe4d/llama.cpp
UPSTREAM=527b67126            # the upstream ggml-org/llama.cpp commit the branch is based on
BRANCH=origin/qwen4-decode
[[ -f $MODEL ]] || { echo "no such file: $MODEL" >&2; exit 1; }
MODEL=$(realpath "$MODEL")
[[ -n ${GPU:-} ]] && export HIP_VISIBLE_DEVICES=$GPU

mkdir -p "$WORK"
cd "$WORK"
if [[ ! -d src ]]; then
    echo "== cloning $REPO"
    git clone -q --filter=blob:none --no-checkout "$REPO" src
fi
git -C src fetch -q origin

build() {  # name ref
    local name=$1 ref=$2 d=$WORK/$1
    [[ -d $d ]] || git -C src worktree add -q --detach "$d" "$ref"
    git -C "$d" checkout -q --detach "$ref"
    echo "== building $name ($(git -C "$d" log -1 --format='%h %s' | cut -c1-70)), log in $WORK/$name-build.log"
    {
        HIPCXX="$(hipconfig -l)/clang" HIP_PATH="$(hipconfig -R)" cmake -S "$d" -B "$d/build" -DGGML_HIP=ON \
            -DGPU_TARGETS=gfx1201 -DCMAKE_BUILD_TYPE=Release -DLLAMA_BUILD_TESTS=OFF -DLLAMA_USE_PREBUILT_UI=OFF
        cmake --build "$d/build" -j"$(nproc)" --target llama-bench
    } > "$WORK/$name-build.log" 2>&1 || { echo "build failed, see $WORK/$name-build.log" >&2; exit 1; }
}
build upstream "$UPSTREAM"
build branch "$BRANCH"
[[ ${BENCH:-1} == 1 ]] || exit 0

CSV=$WORK/results.csv
: > "$CSV"
for name in upstream branch upstream branch; do
    echo "== $name"
    "$WORK/$name/build/bin/llama-bench" -m "$MODEL" -ngl 99 -fa 1 -lm "${LM:-dio}" -lzm on \
        -ot per_layer_token_embd=CPU -p 3 -n 256 -r "${REPS:-5}" -o csv -oe md \
        | sed "s/^/$name,/" >> "$CSV"
done

echo
echo "== summary (paste this)"
echo "GPU:   $(rocminfo 2>/dev/null | grep -o 'AMD Radeon AI PRO R9700' | head -1 || true)${HIP_VISIBLE_DEVICES:+ (HIP device $HIP_VISIBLE_DEVICES)}"
echo "ROCm:  $(cat "$(hipconfig -R)/.info/version" 2>/dev/null || hipconfig --version)"
echo "Linux: $(uname -r)"
echo "model: $(basename "$MODEL")"
echo "upstream $(git -C "$WORK/upstream" rev-parse --short HEAD), branch $(git -C "$WORK/branch" rev-parse --short HEAD)"
python3 - "$CSV" <<'EOF'
import csv, sys
rows = list(csv.reader(open(sys.argv[1])))
head = next(r for r in rows if "avg_ts" in r)
iA, iP, iG = head.index("avg_ts"), head.index("n_prompt"), head.index("n_gen")
res = {}
for r in rows:
    if r is head or len(r) != len(head) or r[1:] == head[1:]:
        continue
    test = f"pp{r[iP]}" if r[iP] != "0" else f"tg{r[iG]}"
    res.setdefault((test, r[0]), []).append(float(r[iA]))
for test in ("tg256", "pp3"):
    u, b = res.get((test, "upstream"), []), res.get((test, "branch"), [])
    if u and b:
        mu, mb = sum(u) / len(u), sum(b) / len(b)
        print(f"{test:6} upstream {mu:7.2f}  branch {mb:7.2f} tok/s  ({100 * (mb / mu - 1):+.1f}%)   "
              f"runs: {', '.join(f'{x:.2f}' for x in u)} | {', '.join(f'{x:.2f}' for x in b)}")
EOF
