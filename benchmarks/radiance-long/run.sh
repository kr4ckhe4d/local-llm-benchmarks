#!/usr/bin/env bash
# Qwen4-35B-A3B IQ6R on Radiance past 128K: the router preset's config (radiance/qwen4-35B-A3B-iq6r.yaml: both
# cards, tp 2, n-gram table from the NVMe, vision encoder in RAM, MTP up to 6, E4M3 hyper-connection weights) with
# only max-model-len, kv-cache-dtype and host-pool-mib changed. ARMS lines: "name max-model-len kv-dtype host-pool-mib
# [kv-resident [prefix-cache-mib [key=val,...]]]": kv-resident > 0 streams the KV cache from pinned RAM with a VRAM ring that many
# tokens deep (added 2026-12-18 with the 128 GB RAM; default 0, off); prefix-cache-mib defaults to 0; the last field adds any other model keys.
# For each arm: start, record what Radiance reserved (kv line, VRAM, locked RAM); MODE=needle also runs needle.py at
# SIZES (default up to just under the arm's window). Stops the router first, restarts it on exit. MemAvailable
# watchdog kills the container under 3 GiB.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/radiance-long; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
RAD=$HOME/radiance-models/iq6r; RADF=qwen4-35b-a3b-iq6r-mtp-ple8.rad; CK=$HOME/radiance-models/checkpoints
NGDIR=/mnt/fast/radiance-ngram; PORT=8060; NAME=radiance-long; MODE=${MODE:-fit}
ARMS=${ARMS:-"512k-bf16 524288 bf16 6656
512k-i8 524288 i8 6656
1m-i8 1048576 i8 6656"}
exec > >(tee -a $O/run.log) 2>&1
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); if (( a < 3145728 )); then echo "MemAvailable ${a}kB, killing" >&2
    docker kill $NAME >/dev/null 2>&1; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; docker rm -f $NAME >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
vram() { for c in /sys/class/drm/card*/device; do t=$(cat $c/mem_info_vram_total 2>/dev/null) || continue; (( t > 8000000000 )) && printf "%s:%dMiB(gtt %dMiB) " $(basename $(readlink -f $c)) $(( $(cat $c/mem_info_vram_used)/1048576 )) $(( $(cat $c/mem_info_gtt_used)/1048576 )); done; }
while read -r name len kv pool kvres pcache extra; do
  kvres=${kvres:-0}; pcache=${pcache:-0}
  [[ -z $name ]] && continue
  y=$O/$name.yaml
  cat > $y <<YAML
server: {host: 127.0.0.1, port: $PORT}
memory: {gpu-headroom-mib: 512}
models:
  qwen4-iq6r:
    model: $RAD/$RADF
    tp: 2
    host-pool-mib: $pool
    ngram-placement: disk=$NGDIR
    vision-tower-placement: ram
    kv-cache-dtype: $kv
    max-num-seqs: 4
    max-model-len: $len
    prefix-cache-mib: $pcache
    checkpoint-dir: $CK
    num-speculative-tokens: 6
    draft-window: fixed
    draft-depth: adaptive
    draft-depth-load: on
    draft-coupling: on
YAML
  (( kvres > 0 )) && echo "    kv-resident: $kvres" >> $y
  [[ -n ${extra:-} ]] && tr ',' '\n' <<< "$extra" | sed 's/=/: /; s/^/    /' >> $y
  echo "== $name (max-model-len $len, kv $kv, host pool $pool MiB, kv-resident $kvres, prefix cache $pcache MiB${extra:+, $extra}) $(date -u +%T)"
  docker run -d --name $NAME --network host --init --ulimit memlock=-1 --device /dev/kfd --device /dev/dri \
    --security-opt seccomp=unconfined --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=0,1 -e RADIANCE_HC_QUANT_E4M3=1 -v $RAD:$RAD:ro -v $CK:$CK -v $NGDIR:$NGDIR \
    -v $y:/etc/radiance/radiance.yaml:ro stilldeadcode/radiance:2.9.0 --config /etc/radiance/radiance.yaml >/dev/null
  ok=0; t0=$(date +%s); for i in $(seq 900); do
    curl -sf -m2 http://127.0.0.1:$PORT/v1/models >/dev/null && { ok=1; break; }
    docker ps -q -f name=$NAME | grep -q . || break; sleep 1; done
  echo "   up=$ok after $(( $(date +%s)-t0 )) s; VRAM $(vram); RAM avail $(awk '/MemAvailable/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB, locked $(awk '/Mlocked/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB"
  docker logs $NAME > $O/server-$name.log 2>&1
  grep -E "^I kv:|^    kv cache|^    experts|^  elastic|^host_pool|stream|ring|mirror" $O/server-$name.log | head -12 | sed 's/^/   /'
  if (( ok )) && [[ $MODE == needle ]]; then
    sizes=${SIZES:-$( (( len > 600000 )) && echo 262144,524288,786432,1000000 || echo 131072,262144,393216,500000)}
    python3 $D/needle.py --host http://127.0.0.1:$PORT --model qwen4-iq6r --sizes $sizes --json $O/$name.json
    echo "   after: RAM avail $(awk '/MemAvailable/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB, VRAM $(vram)"
    docker logs $NAME > $O/server-$name.log 2>&1
  elif (( ! ok )); then grep -E "^E|rror" $O/server-$name.log | head -5 | cut -c1-300; fi
  docker rm -f $NAME >/dev/null 2>&1; sleep 2
done <<< "$ARMS"
