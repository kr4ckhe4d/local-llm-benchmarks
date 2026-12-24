#!/usr/bin/env bash
# Builds the glimmer-whole-runs branch's museglimmer plugin (~/code/radiance-glimmer, base v2.13.0: glimmer-whole-runs.patch) against the
# stilldeadcode/radiance:2.13.0 image's own headers, in an ubuntu:24.04 container so the .so links the image's libstdc++, then makes
# the image radiance:glimmer-whole-runs = that release with the one plugin file replaced. No ROCm, no kernels: about a minute.
set -eu
W=${W:-/mnt/fast/glimmer-build}; SRC=${SRC:-$HOME/code/radiance-glimmer}; IMG=${IMG:-stilldeadcode/radiance:2.13.0}; TAG=${TAG:-radiance:glimmer-whole-runs}
mkdir -p $W && cd $W && rm -rf opt-radiance src bld img && mkdir -p opt-radiance src img
cid=$(docker create $IMG); docker cp $cid:/opt/radiance/include opt-radiance/include; docker cp $cid:/opt/radiance/lib opt-radiance/lib
docker rm $cid >/dev/null
cp $SRC/arch/museglimmer/{museglimmer.cpp,rad_block_museglimmer_vision.h,rad_museglimmer_chat.h,CMakeLists.txt} src/
cat > build.sh <<'IN'
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null && apt-get install -y -qq --no-install-recommends g++ cmake make >/dev/null
cmake -S /w/src -B /w/bld -DCMAKE_PREFIX_PATH=/opt/radiance -DCMAKE_BUILD_TYPE=Release | tail -2
cmake --build /w/bld -j16 | tail -3
IN
docker run --rm -v $W:/w -v $W/opt-radiance:/opt/radiance ubuntu:24.04 bash /w/build.sh
cp bld/radiance_home/architectures/museglimmer.so img/
printf 'FROM %s\nCOPY museglimmer.so /opt/radiance/share/radiance/architectures/museglimmer.so\n' $IMG > img/Dockerfile
docker build -q -t $TAG img && ls -la img/museglimmer.so
