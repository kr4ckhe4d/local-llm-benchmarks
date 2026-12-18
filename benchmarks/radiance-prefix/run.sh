#!/usr/bin/env bash
# prefix-cache-mib on the router's Radiance presets (2026-12-18, after the RAM went from 30 to 123 GiB): every preset
# had 0 (no pinned host tier for evicted prefixes) to keep locked RAM small. For each ARMS line "preset yaml pcache
# size count": set prefix-cache-mib in the preset's yaml, restart the router, run prefix.py through it, put the yaml
# back. The router is left running.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/radiance-prefix; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
exec > >(tee -a $O/run.log) 2>&1
CUR=""
restore() { [[ -n $CUR && -f $O/orig.yaml ]] && cp $O/orig.yaml $CUR; CUR=""; }
trap 'restore; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh start >/dev/null 2>&1; echo "== done $(date -u +%T)"' EXIT
while read -r preset yaml pcache size count; do
  [[ -z $preset ]] && continue
  y=$REPO/radiance/$yaml; cp $y $O/orig.yaml; CUR=$y
  sed -i "s/^    prefix-cache-mib: .*/    prefix-cache-mib: $pcache/" $y
  echo "== $preset prefix-cache-mib $pcache, $count x ${size} tokens $(date -u +%T)"
  $REPO/switch-model.sh stop >/dev/null 2>&1; sleep 3; $REPO/switch-model.sh start >/dev/null 2>&1
  for i in $(seq 60); do curl -sf -m2 http://127.0.0.1:8090/health >/dev/null && break; sleep 1; done
  python3 $D/prefix.py --host http://127.0.0.1:8090 --model $preset --size $size --count $count --json $O/$preset-p$pcache.json
  echo "   locked RAM $(awk '/Mlocked/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB, available $(awk '/MemAvailable/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB"
  grep -E 'prefix|host tier' /tmp/llama-server.log | grep -i -E 'mib|gib' | tail -3 | cut -c1-250 | sed 's/^/   /'
  restore
done <<< "${ARMS:?}"
