#!/usr/bin/env bash
# After prefix-cache-mib 16384 went into every Radiance preset (2026-12-18): restart the router, then load each preset
# through it and run needle.py at SIZES, to check the 16 GiB pinned tier costs no decode speed and every preset loads.
# PCACHE=N sets prefix-cache-mib N in each preset's yaml for its run (restored after; the router restarts per preset).
set -u
REPO=$HOME/code/local-llm-benchmarks; O=${OUT:-$REPO/benchmarks/radiance-prefix/verify-$(date +%Y%m%d-%H%M)}; mkdir -p $O
exec > >(tee -a $O/run.log) 2>&1
CUR=""; trap '[[ -n $CUR ]] && cp $O/orig.yaml $CUR; curl -sf -m3 http://127.0.0.1:8090/health >/dev/null || $REPO/switch-model.sh start >/dev/null 2>&1' EXIT
$REPO/switch-model.sh stop >/dev/null 2>&1; sleep 3; $REPO/switch-model.sh start >/dev/null 2>&1
for i in $(seq 60); do curl -sf -m2 http://127.0.0.1:8090/health >/dev/null && break; sleep 1; done
while read -r preset sizes; do
  [[ -z $preset ]] && continue
  if [[ -n ${PCACHE:-} ]]; then
    y=$(awk -v p="[$preset]" '$0==p{f=1;next} /^\[/{f=0} f&&/^model/{print $3}' $REPO/models-preset.ini)
    cp $y $O/orig.yaml; CUR=$y; sed -i "s/^    prefix-cache-mib: .*/    prefix-cache-mib: $PCACHE/" $y
    $REPO/switch-model.sh stop >/dev/null 2>&1; sleep 3; $REPO/switch-model.sh start >/dev/null 2>&1
    for i in $(seq 60); do curl -sf -m2 http://127.0.0.1:8090/health >/dev/null && break; sleep 1; done
  fi
  echo "== $preset${PCACHE:+ (prefix-cache-mib $PCACHE)} $(date -u +%T)"
  python3 $REPO/benchmarks/radiance-long/needle.py --host http://127.0.0.1:8090 --model $preset --sizes ${sizes:-8192,65536} --json $O/$preset${PCACHE:+-p$PCACHE}.json
  [[ -n ${PCACHE:-} ]] && { cp $O/orig.yaml $CUR; CUR=""; }
  echo "   locked RAM $(awk '/Mlocked/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB, available $(awk '/MemAvailable/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB"
done <<< "${PRESETS:?}"
echo "== done $(date -u +%T)"
