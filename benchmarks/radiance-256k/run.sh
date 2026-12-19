#!/usr/bin/env bash
# One 256K preset per model (2026-12-19, user: "for all presets only keep 256 context"): load each through the router,
# record what it reserved (Radiance's kv and host-pool lines, VRAM, locked RAM), then needle.py at ~250K tokens (five
# facts spread through wikitext, recall + prefill + a 400-token summary decode). One model at a time; unloads after.
set -u
REPO=$HOME/code/local-llm-benchmarks; D=$REPO/benchmarks/radiance-256k; O=${OUT:-$D/run-$(date +%Y%m%d-%H%M)}; mkdir -p $O
R=http://127.0.0.1:8090; SIZES=${SIZES:-250000}
MODELS=${MODELS:-"qwen4-35B-A3B-radiance-iq6r-256k qwen4-35B-A3B-radiance-iq8r-256k huihui-qwen4-35B-A3B-abliterated-radiance-iq8r-256k inkling-2-mini-radiance-u6e-256k huihui-inkling-2-mini-abliterated-radiance-u6e-256k mistral5-nano-radiance-iq8r-256k bonsai2.5-27B-ternary-vision-256k gemma4-12B-radiance-i8g-256k"}
exec > >(tee -a $O/run.log) 2>&1
vram() { for c in /sys/class/drm/card*/device; do t=$(cat $c/mem_info_vram_total 2>/dev/null) || continue; (( t > 8000000000 )) && printf "%s:%dMiB " $(basename $(readlink -f $c)) $(( $(cat $c/mem_info_vram_used)/1048576 )); done; }
for M in $MODELS; do
  echo "== $M $(date +%T)"
  curl -s -m 600 $R/v1/chat/completions -H 'Content-Type: application/json' \
    -d "{\"model\":\"$M\",\"messages\":[{\"role\":\"user\",\"content\":\"Say OK.\"}],\"max_tokens\":2048}" \
    | python3 -c 'import sys,json; d=json.load(sys.stdin); print("load:", "error " + json.dumps(d["error"])[:300] if "error" in d else "ok")' 2>&1
  c=$(docker ps -q -f label=radiance-router | head -1)
  [ -n "$c" ] && docker logs $c 2>&1 | grep -E -i 'kv cache|kv:|host pool|uses .* MiB of room|max-model-len|tokens of kv|error|refus' | grep -v -i 'checkpoint' | cut -c1-200 | head -12
  echo "vram $(vram)  locked $(awk '/Mlocked/{printf "%.1f GiB", $2/1048576}' /proc/meminfo)  avail $(awk '/MemAvailable/{printf "%.1f GiB", $2/1048576}' /proc/meminfo)"
  python3 $REPO/benchmarks/radiance-long/needle.py --host $R --model $M --sizes $SIZES --json $O/$M.json 2>&1 | grep -v -E '^\s*$' | tail -4
  curl -s -X POST -m 120 $R/models/unload -H 'Content-Type: application/json' -d "{\"model\":\"$M\"}" >/dev/null; sleep 8
done
echo "== done $(date +%T)"
