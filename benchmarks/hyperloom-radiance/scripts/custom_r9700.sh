#!/bin/bash
# Hyperloom entrypoint (--framework custom) for Radiance serving Qwen4-35B-A3B IQ6R the way the router does.
#
# Runs inside the hyperloom-radiance container (Radiance's own `build` stage image plus Hyperloom), which holds the
# 2.9.0 tree at /src and its configured build at /build (gfx1201 only, ccache launcher, VOPD-repeatable compiler).
#  1. build: the snapshot Hyperloom hands over (FRAMEWORK_REPO_PATH) is copied into /src by content (sync_tree.py,
#     in Python so Hyperloom's read check sees the copy being read), so only the
#     files that differ get new times and ninja recompiles just those; ccache (/mnt/fast/hyperloom/radiance-ccache)
#     keeps compiles across reverts. Then installed to /opt/radiance.
#  2. serve: the router's config (radiance/qwen4-35B-A3B-iq6r.yaml in local-llm-benchmarks): tp 2 over the cards
#     Hyperloom leases (ROCR_VISIBLE_DEVICES, 9070 XT = rank 0), host pool 6.5 GiB, n-gram table from the NVMe,
#     MTP up to 6, RADIANCE_HC_QUANT_E4M3=1. A watchdog kills it if MemAvailable drops under 3 GiB.
#  3. measure: radbench.py (decode objective + quality gate) writes $RESULT_DIR/inferencex_result.json.
# PROFILE=1 (a profile round) serves with profile-ops (every op timed; slower) and leaves the per-op table Radiance
# prints at shutdown in the trace directory.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=${FRAMEWORK_REPO_PATH:?FRAMEWORK_REPO_PATH not set}
RESULT_DIR=${RESULT_DIR:?RESULT_DIR not set}
OUT=$RESULT_DIR/${RESULT_FILENAME:-inferencex_result}.json
PORT=${RADBENCH_PORT:-8071}
JOBS=${RADBENCH_JOBS:-8}
mkdir -p "$RESULT_DIR"
say() { echo "radiance-test $(date -u +%T): $*"; }

# ---------------------------------------------------------------------------------------------------- build
exec 9>/tmp/radiance-build.lock
flock 9
export CCACHE_DIR=/mnt/fast/hyperloom/radiance-ccache CCACHE_MAXSIZE=20G CCACHE_DEPEND=1
export CCACHE_EXTRAFILES=/opt/rocm-repeatable/lib/llvm/lib/$(basename "$(readlink -f /opt/rocm/lib/llvm/lib/libLLVM.so)")
t0=$(date +%s)
changed=$(python3 "$HERE/sync_tree.py" "$SRC" /src) || { say "sync failed"; exit 1; }
say "synced the snapshot into /src: $changed file(s) differ"
if ! cmake --build /build -j"$JOBS" > "$RESULT_DIR/build.log" 2>&1; then
    tail -40 "$RESULT_DIR/build.log"; say "build failed"; exit 1
fi
cmake --install /build > "$RESULT_DIR/install.log" 2>&1 || { tail -20 "$RESULT_DIR/install.log"; say "install failed"; exit 1; }
mkdir -p /opt/radiance/share/radiance/recipes && cp /src/data/recipes/*.recipe /opt/radiance/share/radiance/recipes/
say "built and installed in $(( $(date +%s) - t0 )) s ($(ccache -s 2>/dev/null | grep -iE '^ *hits' | head -1 | xargs))"
flock -u 9

# ---------------------------------------------------------------------------------------------------- serve
M=/home/nipuna/radiance-models/iq6r; CK=/home/nipuna/radiance-models/checkpoints; NG=/mnt/fast/radiance-ngram
TP=${TP:-2}
Y=$RESULT_DIR/radiance.yaml
cat > "$Y" <<YAML
server: {host: 127.0.0.1, port: $PORT}
memory: {gpu-headroom-mib: 512}
models:
  qwen4-iq6r:
    model: $M/qwen4-35b-a3b-iq6r-mtp-ple8.rad
    tp: $TP
    host-pool-mib: 6656
    ngram-placement: disk=$NG
    vision-tower-placement: ram
    kv-cache-dtype: bf16
    max-num-seqs: 4
    max-model-len: 131072
    prefix-cache-mib: 0
    checkpoint-dir: $CK
    num-speculative-tokens: 6
    draft-window: fixed
    draft-depth: adaptive
    draft-depth-load: on
    draft-coupling: on
YAML
[[ ${PROFILE:-0} == 1 ]] && echo "    profile-ops: true" >> "$Y"
export RADIANCE_HC_QUANT_E4M3=1 GPU_MAX_ALLOC_PERCENT=100 GPU_MAX_HEAP_SIZE=100
[[ ${PROFILE:-0} == 1 ]] && export RADIANCE_PROFILE_EVERY=1000000
say "serving on cards ROCR_VISIBLE_DEVICES=${ROCR_VISIBLE_DEVICES:-unset}, tp $TP, profile ${PROFILE:-0}"
pkill -9 -f "/opt/radiance/bin/radiance --config" 2>/dev/null; sleep 1
setsid /opt/radiance/bin/radiance --config "$Y" > "$RESULT_DIR/server.log" 2>&1 &
SRV=$!
( while sleep 0.5; do
    a=$(awk '/MemAvailable/{print $2}' /proc/meminfo)
    if (( a < 3145728 )); then echo "radiance-test: MemAvailable ${a} kB, killing the server" >&2; kill -9 $SRV; exit; fi
    kill -0 $SRV 2>/dev/null || exit
  done ) & WD=$!
stop() {
    kill $WD 2>/dev/null
    if kill -0 $SRV 2>/dev/null; then
        kill -TERM $SRV                                 # prints the profile-ops table and final stats
        for _ in $(seq ${1:-10}); do kill -0 $SRV 2>/dev/null || break; sleep 1; done
        kill -9 $SRV 2>/dev/null                        # tp 2 can hang after its final stats
    fi
    wait $SRV 2>/dev/null
    for _ in $(seq 60); do                              # wait for the VRAM to come back before the next test
        used=0; for c in /sys/class/drm/card*/device; do
            t=$(cat $c/mem_info_vram_total 2>/dev/null) || continue
            (( t > 15000000000 )) && used=$(( used + $(cat $c/mem_info_vram_used) / 1048576 ))
        done
        (( used < 3500 )) && break; sleep 1
    done
}
trap 'stop 10' EXIT
ok=0; t0=$(date +%s)
for _ in $(seq 900); do
    curl -sf -m2 "http://127.0.0.1:$PORT/v1/models" > /dev/null && { ok=1; break; }
    kill -0 $SRV 2>/dev/null || break
    sleep 1
done
if (( ! ok )); then grep -E '^E|error|Error' "$RESULT_DIR/server.log" | head -10; say "server did not come up"; exit 1; fi
say "server up after $(( $(date +%s) - t0 )) s"

# ---------------------------------------------------------------------------------------------------- measure
if [[ ${PROFILE:-0} == 1 ]]; then
    python3 "$HERE/radbench.py" "http://127.0.0.1:$PORT" qwen4-iq6r "$OUT" --quick || { say "radbench failed"; exit 1; }
    stop 120
    trap - EXIT
    P=${VLLM_TORCH_PROFILER_DIR:-$RESULT_DIR/profile}; mkdir -p "$P"
    cp "$RESULT_DIR/server.log" "$P/radiance-profile-ops.log"
    say "profile-ops table in $P/radiance-profile-ops.log (profiled speeds are not real speeds)"
else
    python3 "$HERE/radbench.py" "http://127.0.0.1:$PORT" qwen4-iq6r "$OUT" || { say "radbench failed"; exit 1; }
fi
# A baseline must leave a quality reference where Hyperloom says (HYPERLOOM_QUALITY_REF_WRITE, a path in a quality_ref/
# folder it keeps for the session). The gate compares with the BF16 reference, not with this; it records what the
# baseline measured, its quality numbers and greedy answers, for the record.
if [[ -n ${HYPERLOOM_QUALITY_REF_WRITE:-} ]]; then
    mkdir -p "$(dirname "$HYPERLOOM_QUALITY_REF_WRITE")"
    cp "$OUT" "$(dirname "$HYPERLOOM_QUALITY_REF_WRITE")/radbench-baseline.json"
    say "quality reference written to $(dirname "$HYPERLOOM_QUALITY_REF_WRITE")/radbench-baseline.json"
fi
say "report: $OUT"
