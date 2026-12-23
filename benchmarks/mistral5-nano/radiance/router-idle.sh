#!/usr/bin/env bash
# Does the router free the cards when a Radiance preset goes idle, without cutting a long reply? Restarts the router with a
# 20 s idle limit instead of 900, asks for a reply that takes longer than that, waits for the unload, then loads it again.
# Usage: router-idle.sh PRESET. Leaves the router running with the short limit: restart it afterwards.
set -u; M=${1:?preset}; H=http://127.0.0.1:8090; LOG=/tmp/llama-server.log
used() { for c in 0000:07:00.0 0000:03:00.0; do echo -n "$(( $(cat /sys/bus/pci/devices/$c/mem_info_vram_used) / 1048576 )) "; done; }
ram() { awk '/MemAvailable/{printf "%.0f", $2/1048576}' /proc/meminfo; }
state() { curl -s $H/v1/models | python3 -c 'import json,sys; print(next(m["status"]["value"] for m in json.load(sys.stdin)["data"] if m["id"]==sys.argv[1]))' "$M"; }
ask() { python3 - "$H" "$M" "$1" "$2" <<'PY'
import json, sys, time, urllib.request
h, m, text, n = sys.argv[1:]
b = {"model": m, "messages": [{"role": "user", "content": text}], "max_tokens": int(n), "ignore_eos": True}
t = time.time(); r = urllib.request.Request(h + "/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"})
d = json.load(urllib.request.urlopen(r, timeout=300))
print(f"  reply: {d['usage']['completion_tokens']} tokens in {time.time() - t:.1f} s, finish {d['choices'][0]['finish_reason']}")
PY
}
SLEEP_IDLE=20 "$HOME/llama.cpp/switch-model.sh" router >/dev/null 2>&1
echo "before: VRAM $(used)MiB, RAM available $(ram) GiB, $(state)"
echo "load and a short reply"; ask "Reply with the word ready." 64
echo "loaded: VRAM $(used)MiB, RAM available $(ram) GiB, $(state)"
echo "a reply longer than the 20 s limit"; ask "Write a very long story about a lighthouse keeper, at least 10,000 words." 7000
t0=$(date +%s); while [ "$(state)" = loaded ] && (( $(date +%s) - t0 < 90 )); do sleep 1; done
echo "idle $(( $(date +%s) - t0 )) s later: VRAM $(used)MiB, RAM available $(ram) GiB, $(state)"
echo "asked again"; ask "Reply with the word ready." 64
echo "now $(state)"; grep -a -E 'radiance-child: (stopping|after|ready)' $LOG | sed 's/^\[[0-9]*\] /  log: /'
