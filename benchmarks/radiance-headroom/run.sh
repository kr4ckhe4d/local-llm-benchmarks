#!/usr/bin/env bash
# Per-card headroom on the Qwen4 router presets. Radiance sizes one VRAM split for both cards from the RX 9070 XT
# (16 GB), so the R9700 (32 GB) keeps ~16 GB idle. memory.card-headroom-mib naming a card lets the bigger card fill
# that room with resident experts, but only under placement expert_tiered (core 5e0cd1e2, Radiance >= 2.3.0); the
# router configs leave placement on auto. Mistral 5 Nano gained 9% decode from it alone (mistral5-nano-radiance.md).
# Arms, for each config in CONFIGS (the router's own yaml, started by radiance-child.py as the router starts it):
#   as-is      the router config, prefix cache off for the measurement
#   tiered     + placement: expert_tiered
#   tiered-hr  + placement: expert_tiered + memory.card-headroom-mib {0: 512}
# Each: engine-bench decode + prefill + 32K depth (RUNS runs), VRAM per card, placement lines. Router stopped, restarted
# on exit; MemAvailable watchdog.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/radiance-headroom; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
CONFIGS=${CONFIGS:-"qwen4-35B-A3B-iq6r qwen4-35B-A3B-iq8r"}; ARMS=${ARMS:-"as-is tiered tiered-hr"}; RUNS=${RUNS:-2}; PORT=8060
( while sleep 0.5; do a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); if (( a < 3145728 )); then echo "MemAvailable ${a}kB, killing" >&2
    docker ps -q -f label=radiance-router | xargs -r docker kill >/dev/null; fi; done ) & MW=$!
cleanup() { kill $MW 2>/dev/null; exec 3>&- 2>/dev/null; sleep 8; docker ps -q -f label=radiance-router | xargs -r docker rm -f >/dev/null
  curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh router nothink >/dev/null 2>&1; echo "== done $(date -u +%T)"; }
trap cleanup EXIT
$REPO/switch-model.sh stop >/dev/null; sleep 3
vram() { for c in /sys/class/drm/card*/device; do t=$(cat $c/mem_info_vram_total 2>/dev/null) || continue; (( t > 8000000000 )) && printf "%s:%dMiB " $(basename $(readlink -f $c)) $(( $(cat $c/mem_info_vram_used)/1048576 )); done; }
for c in $CONFIGS; do for arm in $ARMS; do
  y=$O/$c-$arm.yaml; cp $REPO/radiance/$c.yaml $y
  sed -i 's/^\(    prefix-cache-mib:\).*/\1 0/' $y
  if [[ $arm != as-is ]]; then sed -i "0,/^    tp:/s//    placement: expert_tiered\n    tp:/" $y; fi
  if [[ $arm == tiered-hr ]]; then sed -i 's/^memory: {\(.*\)}$/memory: {\1, card-headroom-mib: {0: 512}}/' $y; fi
  echo "== $c $arm $(date -u +%T)"; grep -E '^memory|placement|host-pool' $y | sed 's/^/   /'
  rm -f $O/fifo; mkfifo $O/fifo
  python3 $REPO/radiance/radiance-child.py -m $y --port $PORT -a qwen4 < $O/fifo > $O/child-$c-$arm.out 2> $O/child-$c-$arm.log & CP=$!
  exec 3>$O/fifo
  ok=0; for i in $(seq 900); do grep -q '"ready"' $O/child-$c-$arm.out && { ok=1; break; }; kill -0 $CP 2>/dev/null || break; sleep 1; done
  echo "   up=$ok; VRAM $(vram); RAM avail $(awk '/MemAvailable/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB, locked $(awk '/Mlocked/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB"
  n=$(docker ps -q -f label=radiance-router | head -1); [[ -n $n ]] && docker logs $n > $O/server-$c-$arm.log 2>&1
  grep -E "placement resolved|--placement|vram split  |uses .* MiB of room|host pool: re-split|leaves .* experts off" $O/server-$c-$arm.log | head -6 | cut -c1-220 | sed 's/^/   /'
  if (( ok )); then
    python3 $REPO/benchmarks/radiance-q6/engine-bench.py --host http://127.0.0.1:$PORT --model qwen4 \
      --tests decode,prefill,depth --runs $RUNS --depths 32768 --json $O/$c-$arm.json 2>&1 | grep -E "^(==|prefill|depth)"
  else tail -5 $O/child-$c-$arm.log; grep -E "^E" $O/server-$c-$arm.log | head -3 | cut -c1-250; fi
  exec 3>&-; wait $CP 2>/dev/null; sleep 3
done; done
