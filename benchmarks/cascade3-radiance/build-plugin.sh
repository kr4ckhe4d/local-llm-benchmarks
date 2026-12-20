#!/usr/bin/env bash
# Builds the cascade3-nemotronh branch's nemotronh plugin (~/code/radiance, base v2.11.0) out of tree against the
# stilldeadcode/radiance:2.11.0 image's installed prefix (headers + cmake package), in an ubuntu:24.04 container so the
# .so links the image's own libstdc++. The branch's arch/common/rad_block_moe_q.h replaces the image's copy (the plugin
# compiles it in). The result goes to $W/home/architectures/nemotronh.so; mounting $W/home first on RADIANCE_HOME
# shadows the image's plugin (convert.sh, compare.sh, calib.sh). No image rebuild (no ROCm or LLVM stage).
set -eu
W=${W:-/mnt/fast/cascade3-build}; SRC=${SRC:-$HOME/code/radiance}; IMG=${IMG:-stilldeadcode/radiance:2.11.0}
mkdir -p $W && cd $W && rm -rf opt-radiance src bld && mkdir -p opt-radiance src home/architectures
cid=$(docker create $IMG); docker cp $cid:/opt/radiance/include opt-radiance/include; docker cp $cid:/opt/radiance/lib opt-radiance/lib
docker rm $cid >/dev/null
cp $SRC/arch/nemotronh/{nemotronh.cpp,radio.h,rad_block_lilicorr.h,CMakeLists.txt} src/
cp $SRC/arch/common/rad_block_moe_q.h opt-radiance/include/radiance/arch/
cat > build.sh <<'IN'
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null && apt-get install -y -qq --no-install-recommends g++ cmake make >/dev/null
cmake -S /w/src -B /w/bld -DCMAKE_PREFIX_PATH=/opt/radiance -DCMAKE_BUILD_TYPE=Release | tail -2
cmake --build /w/bld -j16 | tail -3
IN
docker run --rm -v $W:/w -v $W/opt-radiance:/opt/radiance ubuntu:24.04 bash /w/build.sh
cp bld/radiance_home/architectures/nemotronh.so home/architectures/ && ls -la home/architectures
