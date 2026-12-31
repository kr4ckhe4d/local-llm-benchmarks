#!/usr/bin/env bash
# The four PyTorch/ROCm wheels the image needs, for RDNA 4 (gfx1201) only. The full set for every AMD GPU is about 9 GB.
set -euo pipefail
D=${1:-/mnt/fast/comfyui/wheels}; mkdir -p "$D"; cd "$D"
S=https://stable.repo.amd.com/rocm/core/whl-next; L=10.2.0-py3-none-linux_x86_64.whl
printf '%s\n' "$S/rocm-sdk-core/rocm_sdk_core-$L" "$S/rocm-sdk-libraries/rocm_sdk_libraries-$L" \
  "$S/rocm-sdk-device-gfx1201/rocm_sdk_device_gfx1201-$L" \
  "https://download-r2.pytorch.org/whl/rocm10.2/torch-2.16.0%2Brocm10.2-cp312-cp312-manylinux_2_28_x86_64.whl" |
xargs -P4 -I{} sh -c 'f=$(basename "$1" | sed s/%2B/+/); [ -f "$f" ] && exit 0; curl -fsSL --retry 5 -C - -o "$f.part" "$1" && mv "$f.part" "$f"' _ {}
for f in *.whl; do python3 -I -m zipfile -t "$f" >/dev/null && echo "ok $f"; done
