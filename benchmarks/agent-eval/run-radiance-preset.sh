#!/usr/bin/env bash
# Run a hook (an agent-eval run) against a router preset that Radiance serves, without the router: radiance-child.py
# starts the preset's own yaml exactly as the router would, on a free port from 8060 on, and is told to exit when the hook is done.
# The router must be off; it is left off.
#   YAML=qwen4-35B-A3B-iq6r MODEL=qwen4-35B-A3B-radiance-iq6r-256k LABEL=qwen4-35B-A3B-iq6r-think \
#     HOOK=../deepseek-v41-1214/hook-think.sh OUT=dir ./run-radiance-preset.sh
# HOOK is called as NAME PORT OUTDIR with MODEL and LABEL in the environment. A watchdog kills the container when
# MemAvailable falls below MINFREE_MIB.
set -u
REPO=$HOME/code/local-llm-benchmarks; MINFREE_MIB=${MINFREE_MIB:-5120}
: "${YAML:?radiance/NAME.yaml}" "${MODEL:?preset name}" "${LABEL:?results label}" "${HOOK:?script}" "${OUT:?output dir}"
export MODEL LABEL; mkdir -p "$OUT"
curl -sf -m3 http://127.0.0.1:8090/health >/dev/null && { echo "the router is up; stop it first"; exit 1; }
# a port with no connection left on it: the closed ones of a Radiance before 2.13 keep a 2.13 server off its port for a minute (it binds with SO_REUSEADDR alone, they were opened with SO_REUSEPORT)
for PORT in $(seq 8060 8079) none; do [ $PORT != none ] && [ -z "$(ss -Htan "sport = :$PORT")" ] && break; done
[ $PORT != none ] || { echo "ports 8060 to 8079 are taken"; exit 1; }
( while sleep 0.5; do a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); if (( a < MINFREE_MIB )); then
    echo "WATCHDOG: MemAvailable ${a} MiB, killing the container" | tee -a "$OUT/watchdog.log" >&2
    docker ps -q -f label=radiance-router | xargs -r docker kill >/dev/null; sleep 5; fi; done ) & MW=$!
CP=
cleanup() { kill $MW 2>/dev/null; exec 3>&- 2>/dev/null; [[ -n $CP ]] && wait $CP 2>/dev/null; rm -f "$OUT/fifo"; echo "== done $(date +%T)"; }
trap cleanup EXIT
vram() { for c in /sys/class/drm/card*/device; do t=$(cat $c/mem_info_vram_total 2>/dev/null) || continue; (( t > 8000000000 )) && printf "%s:%dMiB " "$(basename "$(readlink -f $c)")" $(( $(cat $c/mem_info_vram_used)/1048576 )); done; }
mem() { awk '/MemAvailable/{a=$2}/^Mlocked/{l=$2}END{printf "RAM avail %.1f GiB, locked %.1f GiB", a/1048576, l/1048576}' /proc/meminfo; }
echo "== $YAML as $MODEL $(date +%T); before: $(vram) $(mem)"
cp "$REPO/radiance/$YAML.yaml" "$OUT/preset.yaml"
rm -f "$OUT/fifo"; mkfifo "$OUT/fifo"
python3 "$REPO/radiance/radiance-child.py" -m "$REPO/radiance/$YAML.yaml" --port $PORT -a "$MODEL" < "$OUT/fifo" > "$OUT/child.out" 2> "$OUT/child.log" & CP=$!
exec 3>"$OUT/fifo"
ok=0; for _ in $(seq 900); do grep -q '"ready"' "$OUT/child.out" && { ok=1; break; }; kill -0 $CP 2>/dev/null || break; sleep 1; done
echo "   up=$ok; $(vram) $(mem)"
(( ok )) || { tail -15 "$OUT/child.log"; exit 1; }
docker ps -f label=radiance-router --format '   {{.Names}} {{.Image}}'
"$HOOK" "$LABEL" $PORT "$OUT"
echo "   after: $(vram) $(mem)"
