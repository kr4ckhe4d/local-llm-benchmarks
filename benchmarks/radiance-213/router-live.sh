#!/bin/bash
# router-live.sh PRESET OUT [OLD_NAME]: a preset with a new setup through the router itself: how long the first request takes with the load (asked by one of its old names, so that is tested too),
# which image serves it, and then the tests of ../qwen4-speed/router-check.sh (coding turns, speed probes, image and tools, thinking levels, recall at 245K tokens).
# One preset after the other makes the router change models each time, tens of GiB of locked RAM included.
set -u; D=$(cd "$(dirname "$0")" && pwd); M=$1; O=$(realpath -m "$2"); OLD=${3:-$M}; mkdir -p "$O"
{ echo "== $(date +%T) $M, asked for as $OLD"; echo "   loaded before: $(docker ps --format '{{.Image}}' -f name=radiance-router | tr '\n' ' ')"
  python3 - "$OLD" <<'PY'
import json, sys, time, urllib.request
for text in ("What is 17*23? Answer with the number only.", "And 19*21? The number only."):
    b = {"model": sys.argv[1], "messages": [{"role": "user", "content": text}], "max_tokens": 12288, "temperature": 0, "reasoning_effort": "none"}; t = time.time()
    r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8090/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=900))
    print(f"   {text} {r['choices'][0]['message']['content']!r} after {time.time() - t:.2f} s", flush=True)
PY
  docker ps --format '   now {{.Image}}, {{.Status}}' -f name=radiance-router; awk '/^Unevictable/{printf "   locked RAM %.1f GiB\n", $2/1048576} /^MemAvailable/{printf "   RAM available %.1f GiB\n", $2/1048576}' /proc/meminfo
  for c in 0000:07:00.0 0000:03:00.0; do echo "   $c $(($(cat /sys/bus/pci/devices/$c/mem_info_vram_used) / 1048576)) MiB"; done; } 2>&1 | tee "$O/load.txt"
MODEL=$M "$D/../qwen4-speed/router-check.sh" "$O" 2>&1 | tee "$O/all.log"
