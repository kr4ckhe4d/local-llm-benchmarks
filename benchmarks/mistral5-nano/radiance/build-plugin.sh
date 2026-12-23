#!/usr/bin/env bash
# Builds a mistrallarge5 plugin that shares the experts out by use (Radiance v2.13.0 plus expert-balance.patch) out of tree
# against the stilldeadcode/radiance:2.13.0 image's own headers, in an ubuntu:24.04 container, as
# ../../cascade3-radiance/build-plugin.sh does for Cascade 3. The patched rad_block_moe_q.h replaces the image's copy
# (the plugin compiles it in). Result: $W/home/architectures/mistrallarge5.so; no image rebuild (no ROCm or LLVM stage).
set -eu
W=${W:-/mnt/fast/mistral5-build}; D=$(dirname "$(readlink -f "$0")"); IMG=${IMG:-stilldeadcode/radiance:2.13.0}; JOBS=${JOBS:-4}
SRC=$(mktemp -d); trap 'rm -rf "$SRC"' EXIT
git -C "${RADIANCE:-$HOME/code/radiance}" archive v2.13.0 arch tests/mistrallarge5_test.cpp | tar x -C "$SRC" && patch -s -d "$SRC" -p1 < "$D/expert-balance.patch"
mkdir -p $W && cd $W && rm -rf opt-radiance src bld && mkdir -p opt-radiance src home/architectures
cid=$(docker create $IMG); docker cp -q $cid:/opt/radiance/include opt-radiance/include; docker cp -q $cid:/opt/radiance/lib opt-radiance/lib
docker rm $cid >/dev/null
cp $SRC/arch/mistrallarge5/* src/
cp $SRC/arch/common/rad_block_moe_q.h opt-radiance/include/radiance/arch/
cat > build.sh <<'IN'
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null && apt-get install -y -qq --no-install-recommends g++ cmake make >/dev/null
cmake -S /w/src -B /w/bld -DCMAKE_PREFIX_PATH=/opt/radiance -DCMAKE_BUILD_TYPE=Release | tail -2
nice -n 19 cmake --build /w/bld -j${JOBS} 2>&1 | grep -vE '^\[|^Scanning|^Consolidate' | tail -30
IN
docker run --rm -e JOBS=$JOBS --cpus $JOBS -v $W:/w -v $W/opt-radiance:/opt/radiance ubuntu:24.04 bash /w/build.sh
cp bld/radiance_home/architectures/mistrallarge5.so home/architectures/ && chmod -R a+rX home && ls -la home/architectures
