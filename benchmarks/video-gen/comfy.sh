#!/usr/bin/env bash
# ComfyUI on the R9700. The router must be down: Radiance and ComfyUI on one card can hang it.
#   comfy.sh up | down | logs        web page: http://127.0.0.1:8188
set -euo pipefail
ROOT=${COMFY_ROOT:-/mnt/fast/comfyui}
CARD=${COMFY_CARD:-0x7551}          # PCI id: 0x7551 = R9700, 0x7550 = RX 9070 XT
case "${1:-}" in
  up)
    if pgrep -x llama-server >/dev/null; then echo "The router is running: switch-model.sh stop first." >&2; exit 1; fi
    node=$(for r in /sys/class/drm/renderD*; do if [[ $(<"$r/device/device") == "$CARD" ]]; then basename "$r"; fi; done)
    docker run -d --name comfyui --user "$(id -u):$(id -g)" -e HOME=/tmp \
      --device /dev/kfd --device "/dev/dri/$node" --group-add "$(stat -c %g /dev/dri/$node)" \
      --memory 88g --memory-swap 88g --shm-size 8g -p 127.0.0.1:8188:8188 \
      -v "$ROOT/models:/opt/ComfyUI/models" -v "$ROOT/output:/opt/ComfyUI/output" \
      -v "$ROOT/input:/opt/ComfyUI/input" -v "$ROOT/user:/opt/ComfyUI/user" \
      -v "$(dirname "$(readlink -f "$0")"):/bench:ro" \
      comfyui:rocm10.2 --listen 0.0.0.0 --use-ck-attention --offline --temp-directory /tmp "${@:2}"
    for _ in $(seq 90); do curl -sf -m 2 127.0.0.1:8188/system_stats && { echo; exit 0; }
      docker ps -q -f name=^comfyui$ | grep -q . || { docker logs --tail 30 comfyui; exit 1; }; sleep 1; done
    docker logs --tail 30 comfyui; exit 1 ;;
  down) docker rm -f comfyui ;;
  logs) docker logs --tail "${2:-50}" comfyui ;;
  *) sed -n 2,3p "$0"; exit 2 ;;
esac
