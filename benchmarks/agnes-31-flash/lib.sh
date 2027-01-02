# Shared by the scripts here: starts Radiance in docker with a RAM watchdog. Never touches the router: it must be down already (the scripts refuse otherwise).
W=/mnt/fast/agnes; N=agnes-rad; PORT=${PORT:-8061}; IMG=${IMG:-radiance:qwen4-deep-chains}; D=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
router_down() { curl -sf -m3 http://127.0.0.1:8090/health >/dev/null && { echo "FAILED: the router is up"; exit 1; }; true; }
watchdog() { ( while sleep 0.5; do a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); (( a < ${MINFREE_MIB:-5120} )) && { echo "WATCHDOG: MemAvailable $a MiB, stopping $1"; docker kill $1; sleep 5; }; done ) >&2 & MW=$!; trap 'kill $MW 2>/dev/null; docker rm -f '$1' >/dev/null 2>&1' EXIT; }
GPU=(--device /dev/kfd --device /dev/dri --security-opt seccomp=unconfined --group-add "$(getent group render | cut -d: -f3)" --group-add "$(getent group video | cut -d: -f3)")
MNT=(-v /mnt/fast/agnes:/mnt/fast/agnes -v /mnt/fast/radiance-models:/mnt/fast/radiance-models:ro -v /mnt/fast/radiance-ngram:/mnt/fast/radiance-ngram -v "$D:$D")
mem() { for c in /sys/class/drm/card*/device; do t=$(cat $c/mem_info_vram_total 2>/dev/null) || continue; (( t > 8000000000 )) && printf "%s:%dMiB " "$(basename "$(readlink -f $c)")" $(( $(cat $c/mem_info_vram_used)/1048576 )); done; awk '/MemAvailable/{a=$2}/^Mlocked/{l=$2}END{printf "RAM avail %.1f GiB, locked %.1f GiB\n", a/1048576, l/1048576}' /proc/meminfo; }
serve() { # YAML LOG [GPUS]: up on $PORT, or exits
  docker rm -f $N >/dev/null 2>&1; docker run -d --name $N --network host --init --ulimit memlock=-1 "${GPU[@]}" -e ROCR_VISIBLE_DEVICES=${3:-0,1} ${ENVV:-} "${MNT[@]}" -v "$1:/etc/radiance/radiance.yaml:ro" $IMG --config /etc/radiance/radiance.yaml >/dev/null
  for _ in $(seq 900); do curl -sf -m2 http://127.0.0.1:$PORT/v1/models >/dev/null && { docker logs $N > "$2" 2>&1; echo "up after $SECONDS s: $(mem)"; return 0; }
    docker ps -q -f name=$N | grep -q . || break; sleep 1; done; docker logs $N > "$2" 2>&1; echo "FAILED to start"; tail -25 "$2" | cut -c1-400; exit 1; }
