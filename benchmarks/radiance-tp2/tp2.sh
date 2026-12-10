#!/usr/bin/env bash
# Radiance IQ6R on one R9700 (tp 1) against both cards (tp 2: RX 9070 XT = ROCm device 0 = rank 0, R9700 = device 1
# = rank 1), the router's served config otherwise (128K bf16 KV, n-gram table read from disk, vision encoder in RAM,
# MTP up to 6 adaptive). Arms: "name gpus tp expert-split [key=value,...]" lines in ARMS (default below); the
# optional last field adds or replaces model keys (e.g. host-pool-mib=4096, ngram-placement=disk=$NGDIR, which
# holds a copy of only the n-gram table: Radiance fills it from the container on the first start). For each: start, record
# what Radiance placed on each card, run engine-bench (decode, prefill + depth at 8K/32K, 1/2/4 streams), stop.
# TESTS and DEPTHS override the engine-bench tests (default decode,prefill,depth,conc) and depths (8192,32768).
# Stops the router first, restarts it on exit. MemAvailable watchdog: kills the container under 3 GiB.
# IMAGE overrides the container image (default stilldeadcode/radiance:latest), e.g. a fork build.
# KLD_REF=ref.json scores each arm with ../chat-kld.py (top-20, teacher-forced) instead of the speed tests.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/radiance-tp2; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
RAD=${RAD:-$HOME/radiance-models/iq6r}; RADF=${RADF:-qwen4-35b-a3b-iq6r-mtp-ple8.rad}; CK=$HOME/radiance-models/checkpoints; NGDIR=${NGDIR:-/mnt/fast/radiance-ngram}; PORT=8060; NAME=radiance-tp2
# RAD/RADF pick another container (default the IQ6R); DRAFT replaces the drafter lines (default: MTP up to 6, adaptive depth).
DRAFT=${DRAFT:-"    num-speculative-tokens: 6
    draft-window: fixed
    draft-depth: adaptive
    draft-depth-load: on
    draft-coupling: on"}
ARMS=${ARMS:-"tp1 1 1 -
tp2-even 0,1 2 -
tp2-96-160 0,1 2 96,160
tp2-64-192 0,1 2 64,192"}
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); if (( a < 3145728 )); then echo "MemAvailable ${a}kB, killing" >&2
    docker kill $NAME >/dev/null 2>&1; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; docker rm -f $NAME >/dev/null 2>&1
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
vram() { for c in /sys/class/drm/card*/device; do t=$(cat $c/mem_info_vram_total 2>/dev/null) || continue; (( t > 8000000000 )) && printf "%s:%dMiB(gtt %dMiB) " $(basename $(readlink -f $c)) $(( $(cat $c/mem_info_vram_used)/1048576 )) $(( $(cat $c/mem_info_gtt_used)/1048576 )); done; }
while read -r name gpus tp split extra; do
  [[ -z $name ]] && continue
  y=$O/$name.yaml
  cat > $y <<YAML
server: {host: 127.0.0.1, port: $PORT}
memory: {gpu-headroom-mib: 512}
models:
  qwen4-iq6r:
    model: $RAD/$RADF
    tp: $tp
    ngram-placement: disk
    vision-tower-placement: ram
    kv-cache-dtype: bf16
    max-num-seqs: 4
    max-model-len: 131072
    prefix-cache-mib: 0
    checkpoint-dir: $CK
$DRAFT
YAML
  [[ $split != - ]] && echo "    expert-split: \"$split\"" >> $y
  for kv in ${extra//,/ }; do k=${kv%%=*}; v=${kv#*=}
    if grep -q "^    $k:" $y; then sed -i "s|^    $k:.*|    $k: $v|" $y; else echo "    $k: $v" >> $y; fi; done
  echo "== $name (gpus $gpus, tp $tp, split $split, ${extra:-no extra keys}) $(date -u +%T)"
  docker run -d --name $NAME --network host --init --ulimit memlock=-1 --device /dev/kfd --device /dev/dri \
    --security-opt seccomp=unconfined --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)" \
    -e ROCR_VISIBLE_DEVICES=$gpus -v $RAD:$RAD:ro -v $CK:$CK -v $NGDIR:$NGDIR -v $y:/etc/radiance/radiance.yaml:ro \
    ${IMAGE:-stilldeadcode/radiance:latest} --config /etc/radiance/radiance.yaml >/dev/null
  ok=0; t0=$(date +%s); for i in $(seq 900); do
    curl -sf -m2 http://127.0.0.1:$PORT/v1/models >/dev/null && { ok=1; break; }
    docker ps -q -f name=$NAME | grep -q . || break; sleep 1; done
  echo "   up=$ok after $(( $(date +%s)-t0 )) s; VRAM $(vram); RAM avail $(awk '/MemAvailable/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB, locked $(awk '/Mlocked/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB"
  docker logs $NAME > $O/server-$name.log 2>&1
  if (( ok )) && [[ -n ${KLD_REF:-} ]]; then
    PORT=$PORT K=20 FORCE_TEMP=0 python3 $REPO/benchmarks/chat-kld.py run $name external $O/kld-$name.json --ref $KLD_REF 2>&1 | tail -2
    python3 $REPO/benchmarks/chat-kld.py cmp $KLD_REF $O/kld-$name.json
    docker logs $NAME > $O/server-$name.log 2>&1
  elif (( ok )); then
    python3 $REPO/benchmarks/radiance-q6/engine-bench.py --host http://127.0.0.1:$PORT --model qwen4-iq6r \
      --tests ${TESTS:-decode,prefill,depth,conc} --runs 1 --depths ${DEPTHS:-8192,32768} --json $O/$name.json 2>&1 | grep -E "^(==|prefill|depth|conc)"
    docker logs $NAME > $O/server-$name.log 2>&1
  else grep -E "^E" $O/server-$name.log | head -5 | cut -c1-300; fi
  docker rm -f $NAME >/dev/null 2>&1; sleep 2
done <<< "$ARMS"
