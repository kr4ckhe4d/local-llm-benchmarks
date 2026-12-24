#!/bin/bash
# live.sh: the four presets that got a new setup on 2026-12-25, one after the other through the router (router-live.sh), each asked for by an old name first; the ones that were slower than before
# in one reply ~240K tokens deep also with very-deep.py; then between the two Qwen4s and back, each with ~36 GiB of locked RAM
cd "$(dirname "$0")" || exit 1; O=router-20261225; H=http://127.0.0.1:8090
./router-live.sh huihui-qwen4-35B-A3B-abliterated-radiance-iq6r-256k ../huihui-qwen4-speed/router-20261225 huihui-qwen4-35B-A3B-abliterated-radiance-iq8r-256k
for x in gemma4-12B-radiance-i8g-256k:gemma4-12b-bf16-vision-256k inkling-2-mini-radiance-u6e-256k:inkling-2-mini-q8-128k huihui-inkling-2-mini-abliterated-radiance-u6e-256k:huihui-inkling-128k; do m=${x%%:*}
  ./router-live.sh "$m" "$O/$m" "${x#*:}"
  case $m in gemma*) echo "== $(date +%T) spoken words"; python3 audio-check.py $H "$m" | tee "$O/$m/audio.txt" ;; esac
  echo "== $(date +%T) ~240K tokens deep"; python3 very-deep.py $H "$m" "$O/$m/very-deep.json" | tee "$O/$m/very-deep.txt"; done
for m in qwen4-35B-A3B-radiance-iq6r-256k huihui-qwen4-35B-A3B-abliterated-radiance-iq6r-256k qwen4-35B-A3B-radiance-iq6r-256k; do echo "== $(date +%T) switch to $m"; python3 - "$m" <<'PY'
import json, sys, time, urllib.request
b = {"model": sys.argv[1], "messages": [{"role": "user", "content": "What is 17*23? Answer with the number only."}], "max_tokens": 12288, "temperature": 0, "reasoning_effort": "none"}; t = time.time()
r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8090/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=900))
print(f"   {r['choices'][0]['message']['content']!r} after {time.time() - t:.1f} s, unload and load included")
PY
done 2>&1 | tee "$O/switch.txt"
echo "== all done $(date +%T)"
