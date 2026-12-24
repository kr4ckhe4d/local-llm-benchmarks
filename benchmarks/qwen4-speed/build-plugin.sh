#!/usr/bin/env bash
# The test image radiance:qwen4-draft: stilldeadcode/radiance:2.13.0 whose Qwen4 plugin takes the temperature of the drafter's law from RADIANCE_MTP_Q_TEMP
# (mtp-q-temp.patch; the q... setups of qwen4-sweep.py). Tried and not used: 1.0, what every release does, was the best. SRC is a Radiance checkout with the tag
# v2.13.0. The build runs in ubuntu:24.04 so that the .so links the image's libstdc++; no ROCm, no kernels, about a minute. (The run of 2026-12-24 used an Ubuntu mirror.)
set -eu
SRC=${SRC:-$HOME/code/radiance-glimmer}; IMG=stilldeadcode/radiance:2.13.0; TAG=${TAG:-radiance:qwen4-draft}; D=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d -p "${TMP_ON:-/mnt/fast}" qwen4-plugin.XXXXXX); trap 'rm -rf "$W" 2>/dev/null || true' EXIT; mkdir "$W/src" "$W/img" "$W/opt"
cid=$(docker create $IMG); docker cp -q "$cid:/opt/radiance/include" "$W/opt/include"; docker cp -q "$cid:/opt/radiance/lib" "$W/opt/lib"; docker rm "$cid" >/dev/null
git -C "$SRC" archive v2.13.0 arch/qwen4exp_fp8 | tar -x -C "$W/src"; patch -d "$W/src" -p1 < "$D/mtp-q-temp.patch"
cat > "$W/build.sh" <<'IN'
set -e; export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null && apt-get install -y -qq --no-install-recommends g++ cmake make >/dev/null
cmake -S /w/src/arch/qwen4exp_fp8 -B /w/bld -DCMAKE_PREFIX_PATH=/opt/radiance -DCMAKE_BUILD_TYPE=Release | tail -2
cmake --build /w/bld -j8 | tail -3; chown -R --reference=/w/src /w/bld
IN
docker run --rm -v "$W:/w" -v "$W/opt:/opt/radiance:ro" ubuntu:24.04 bash /w/build.sh
cp "$W/bld/radiance_home/architectures/qwen4exp_fp8.so" "$W/img/"
printf 'FROM %s\nCOPY qwen4exp_fp8.so /opt/radiance/share/radiance/architectures/qwen4exp_fp8.so\n' $IMG > "$W/img/Dockerfile"; docker build -q -t "$TAG" "$W/img"
