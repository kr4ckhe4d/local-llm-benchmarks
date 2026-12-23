#!/bin/bash
# HOOK for speed-sweep.py: do the cards go quiet after traffic? Radiance issue 1616 (2.11, 2.12): this model under
# expert_tiered could leave a card at 100% busy and ~80 W with no request, until a restart. Reads busy % and watts.
sleep ${SETTLE:-8}
for i in 1 2 3; do
  for c in /sys/class/drm/card?/device; do [ "$(cat $c/mem_info_vram_total 2>/dev/null || echo 0)" -gt 8000000000 ] || continue
    printf "%s busy %s%% %d W   " "$(basename "$(readlink -f $c)" | cut -c6-7)" "$(cat $c/gpu_busy_percent 2>/dev/null)" $(( $(cat $c/hwmon/hwmon*/power1_average 2>/dev/null || echo 0) / 1000000 )); done; sleep 1; done; echo
