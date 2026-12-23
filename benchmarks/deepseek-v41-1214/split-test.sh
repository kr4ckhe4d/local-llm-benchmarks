#!/usr/bin/env bash
# DeepSeek-V4.1-Flash-1214 (Pearcenator V2, 1.83 bpw .rad) on Radiance over both cards (tp 2: RX 9070 XT = rank 0,
# R9700 = rank 1), with the author's fork image. Based on the card's 2 x R9700 + 128 GiB config; what differs here:
# expert-split and card headroom for the uneven cards, one sequence, and a bigger pinned pool (the 9070 XT holds fewer).
# ARMS lines: "name split pool-mib ctx". TESTS: engine-bench tests, or HOOK (called NAME PORT OUTDIR) instead.
# Stops the router first and leaves it as it found it. A watchdog kills the container when MemAvailable < MINFREE_MIB.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/deepseek-v41-1214; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p "$O"
RAD=/mnt/fast/radiance-models/deepseek-v41-1214; F=$RAD/deepseek-v4.1-flash-1214-tp4-phaseb-b5-mxfp4.rad
PORT=8060; NAME=radiance-ds41; IMAGE=${IMAGE:?set IMAGE}; MINFREE_MIB=${MINFREE_MIB:-5120}
ARMS=${ARMS:-"s96 96,288 98304 65536"}
WASUP=0; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null && WASUP=1
( while sleep 0.5; do a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); if (( a < MINFREE_MIB )); then
    echo "WATCHDOG: MemAvailable ${a} MiB, killing $NAME" | tee -a "$O/watchdog.log" >&2; docker kill $NAME >/dev/null 2>&1; sleep 5; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; docker rm -f $NAME >/dev/null 2>&1; (( WASUP )) && $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date +%T)"; }
trap cleanup EXIT
(( WASUP )) && { $REPO/switch-model.sh stop >/dev/null; sleep 3; }
vram() { for c in /sys/class/drm/card*/device; do t=$(cat $c/mem_info_vram_total 2>/dev/null) || continue; (( t > 8000000000 )) && printf "%s:%dMiB " "$(basename "$(readlink -f $c)")" $(( $(cat $c/mem_info_vram_used)/1048576 )); done; }
mem() { awk '/MemAvailable/{a=$2}/^Mlocked/{l=$2}END{printf "RAM avail %.1f GiB, locked %.1f GiB", a/1048576, l/1048576}' /proc/meminfo; }
echo "== image $IMAGE; before: $(vram) $(mem)"
while read -r name split pool ctx; do
  [[ -z $name ]] && continue
  y=$O/$name.yaml
  cat > "$y" <<YAML
server: {host: 127.0.0.1, port: $PORT, kernels: "libr4d,spechub,libavx,libgeneric,libref"}
memory: {gpu-headroom-mib: ${HEADROOM:-512}, card-headroom-mib: {0: ${HEADROOM:-512}}, host-mib: $(( pool + 6144 ))}
models:
  deepseek-v41:
    aliases: [deepseek-v4.1-flash-1214]
    model: $F
    override-chat-template: $RAD/deepseek41-1214-minja.jinja
    tp: 2
    tp-wire: exact
    placement: expert_tiered
    place-shadow-slots: 4
    place-turnover-floor: 4
    expert-fast-adapt: true
    expert-early-promote: true
    draft-expert-placement: auto
    embedding-placement: ram
    vision-tower-placement: ram
    ngram-placement: disk
    host-pool-mib: $pool
    weights-disk-tier: ${DISK:-false}
    expert-profile: $RAD/ds41-1214-live-expert-profile-43l.json
    expert-pin-top: 0.0245
    max-model-len: $ctx
    max-num-seqs: ${SEQS:-1}
    max-num-batched-tokens: ${CHUNK:-4096}
    busy-prefill-chunk: ${CHUNK:-4096}
    checkpoint-interval: ${CKPT:-65536}
    checkpoint-policy: tip-only
    checkpoint-draft-window: true
    prefill-span: 4
    prefill-span-min: 0
    prefill-span-first: on
    prefill-span-pass: step
    prefix-cache-mib: 0
    prefix-cache-ttl: 0
    prefix-resume: nearest
    kv-cache-dtype: fp8
    num-speculative-tokens: 5
    draft-coupling: on
    draft-verify: traversal
    draft-confidence: $RAD/dspark-conf.bin
    draft-max-lanes: 2
    temp: 1.0
    top-p: 0.95
    top-k: 20
YAML
  [[ $split != - ]] && echo "    expert-split: \"$split\"" >> "$y"
  echo "== $name (split $split, pool $pool MiB, ctx $ctx) $(date +%T)"
  docker run -d --name $NAME --network host --init --ulimit memlock=-1 --device /dev/kfd --device /dev/dri \
    --security-opt seccomp=unconfined --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=0,1 -v $RAD:$RAD:ro -v "$y":/etc/radiance/radiance.yaml:ro \
    "$IMAGE" --config /etc/radiance/radiance.yaml >/dev/null || continue
  ok=0; t0=$(date +%s); for _ in $(seq 900); do
    curl -sf -m2 http://127.0.0.1:$PORT/v1/models >/dev/null && { ok=1; break; }
    docker ps -q -f name=$NAME | grep -q . || break; sleep 1; done
  echo "   up=$ok after $(( $(date +%s)-t0 )) s; $(vram) $(mem)"
  docker logs $NAME > "$O/server-$name.log" 2>&1
  grep -iE "vram split|MiB of room|expert-split|unevenly|host pool|resident|refus" "$O/server-$name.log" | head -14 | cut -c1-260 | sed 's/^/   /'
  if (( ok )); then
    if [[ -n ${HOOK:-} ]]; then $HOOK "$name" $PORT "$O"; else
      python3 $REPO/benchmarks/radiance-q6/engine-bench.py --host http://127.0.0.1:$PORT --model deepseek-v41 \
        --tests ${TESTS:-decode,prefill,depth} --runs ${RUNS:-1} --depths ${DEPTHS:-32768} --json "$O/$name.json" 2>&1 | grep -E "^(==|decode|prefill|depth|Trace|.*Error)"; fi
    echo "   after: $(vram) $(mem)"
    docker logs $NAME > "$O/server-$name.log" 2>&1
  else grep -E "^E|error|fail" "$O/server-$name.log" | head -8 | cut -c1-400; tail -5 "$O/server-$name.log" | cut -c1-400; fi
  docker rm -f $NAME >/dev/null 2>&1; sleep 5
done <<< "$ARMS"
