#!/usr/bin/env bash
# Mistral 5 Nano (NemoChonk-Nano-95B-A7B) on Radiance over both cards (tp 2: RX 9070 XT = ROCm device 0 = rank 0,
# R9700 = device 1 = rank 1), from PR #1394's mistrallarge5 port plus the fork's expert-split patch
# (kr4ckhe4d/radiance branch mistral5-expert-split, image radiance:80d85ae191e2), IQ8R trunk + int8 head container.
# Radiance sizes one VRAM split for both cards from the smaller one. Arms (ARMS lines "name split headroom"):
#   even        the port's even 256/256 experts, one common split (upstream's way)
#   even-hr     the same, with memory.card-headroom-mib naming a card, which lets the R9700 spend the room above the
#               9070 XT's on resident experts (core 5e0cd1e2, needs placement expert_tiered)
#   uneven-*    expert-split "A,B" (A on the 9070 XT, B on the R9700) plus the headroom switch
# Each: start, record placement and VRAM, engine-bench decode + prefill + 32K depth (or HOOK NAME PORT OUTDIR instead), stop.
# Stops the router first, restarts it on exit. MemAvailable watchdog kills the container under 3 GiB.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/mistral5-nano/radiance; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
RAD=/mnt/fast/models/mistral5-nano-rad; RADF=${RADF:-nemochonk-nano-iq8r-head.rad}; PORT=8060; NAME=radiance-m5
IMAGE=${IMAGE:-radiance:80d85ae191e2}; POOL=${POOL:-40960}; MTP=${MTP:-2}
ARMS=${ARMS:-"even - no
even-hr - yes
uneven-160-352 160,352 yes
uneven-128-384 128,384 yes"}
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); if (( a < 3145728 )); then echo "MemAvailable ${a}kB, killing" >&2
    docker kill $NAME >/dev/null 2>&1; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; docker rm -f $NAME >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
vram() { for c in /sys/class/drm/card*/device; do t=$(cat $c/mem_info_vram_total 2>/dev/null) || continue; (( t > 8000000000 )) && printf "%s:%dMiB " $(basename $(readlink -f $c)) $(( $(cat $c/mem_info_vram_used)/1048576 )); done; }
echo "== image $IMAGE, container $RADF, host-pool-mib $POOL, MTP $MTP"
while read -r name split hr; do
  [[ -z $name ]] && continue
  y=$O/$name.yaml
  mem="gpu-headroom-mib: 512"; [[ $hr == yes ]] && mem="$mem, card-headroom-mib: {0: 512}"
  cat > $y <<YAML
server: {host: 127.0.0.1, port: $PORT}
memory: {$mem}
models:
  mistral5:
    model: $RAD/$RADF
    tp: 2
    placement: expert_tiered
    host-pool-mib: $POOL
    vision-tower-placement: ram
    kv-cache-dtype: bf16
    max-num-seqs: 4
    max-model-len: 131072
    prefix-cache-mib: 0
    num-speculative-tokens: $MTP
YAML
  [[ $split != - ]] && echo "    expert-split: \"$split\"" >> $y
  echo "== $name (split $split, card headroom $hr) $(date -u +%T)"
  docker run -d --name $NAME --network host --init --ulimit memlock=-1 --device /dev/kfd --device /dev/dri \
    --security-opt seccomp=unconfined --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=0,1 -v $RAD:$RAD:ro -v $y:/etc/radiance/radiance.yaml:ro \
    $IMAGE --config /etc/radiance/radiance.yaml >/dev/null
  ok=0; t0=$(date +%s); for i in $(seq 1200); do
    curl -sf -m2 http://127.0.0.1:$PORT/v1/models >/dev/null && { ok=1; break; }
    docker ps -q -f name=$NAME | grep -q . || break; sleep 1; done
  echo "   up=$ok after $(( $(date +%s)-t0 )) s; VRAM $(vram); RAM avail $(awk '/MemAvailable/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB, locked $(awk '/Mlocked/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB"
  docker logs $NAME > $O/server-$name.log 2>&1
  grep -E "vram split|uses .* MiB of room|expert-split|host pool|resident" $O/server-$name.log | head -8 | cut -c1-250 | sed 's/^/   /'
  if (( ok )) && [[ -n ${HOOK:-} ]]; then
    $HOOK $name $PORT $O
    docker logs $NAME > $O/server-$name.log 2>&1
  elif (( ok )); then
    python3 $REPO/benchmarks/radiance-q6/engine-bench.py --host http://127.0.0.1:$PORT --model mistral5 \
      --tests ${TESTS:-decode,prefill,depth} --runs 1 --depths ${DEPTHS:-32768} --json $O/$name.json 2>&1 | grep -E "^(==|decode|prefill|depth)"
    docker logs $NAME > $O/server-$name.log 2>&1
  else grep -E "^E" $O/server-$name.log | head -5 | cut -c1-300; fi
  docker rm -f $NAME >/dev/null 2>&1; sleep 5
done <<< "$ARMS"
