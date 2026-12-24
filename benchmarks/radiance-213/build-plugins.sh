#!/usr/bin/env bash
# Builds what the branch coupled-drafts changes in Radiance 2.13.0 (~/code/radiance-inkling; coupled-drafts.patch) and makes the image radiance:coupled-drafts = that release with those files replaced:
#   the plugins inkling2, gemma4 and gemma4_bf16 (the last serves the dense Gemma 4 12B), against the image's own headers in an ubuntu:24.04 container, so that they link the image's libstdc++;
#   the kernel library spechub (the draft coupling's; one parameter more), for the cards here (gfx1201) in the ROCm image Radiance's own Dockerfile uses.
# One to two minutes once the ROCm image is cached. CPUS=N limits the cores.
set -eu
W=${W:-/mnt/fast/inkling-build}; SRC=${SRC:-$HOME/code/radiance-inkling}; IMG=${IMG:-stilldeadcode/radiance:2.13.0}; TAG=${TAG:-radiance:coupled-drafts}; CPUS=${CPUS:-16}; PLUGINS="inkling2 gemma4 gemma4_bf16"
mkdir -p $W && cd $W && rm -rf opt-radiance src bld img hip && mkdir -p opt-radiance src img hip/src/plugin hip/src/libr4d
cid=$(docker create $IMG); docker cp -q $cid:/opt/radiance/include opt-radiance/include; docker cp -q $cid:/opt/radiance/lib opt-radiance/lib
docker rm $cid >/dev/null
for h in arch/common/rad_block_dflash2.h arch/common/rad_gemma4_common.h abi/rad_spechub.h; do cp $SRC/$h "$(find opt-radiance/include -name ${h##*/})"; done   # the shared headers, changed too
for a in $PLUGINS; do cp -r $SRC/arch/$a src/; done
cat > build.sh <<'IN'
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null && apt-get install -y -qq --no-install-recommends g++ cmake make >/dev/null
for a in $PLUGINS; do (cmake -S /w/src/$a -B /w/bld/$a -DCMAKE_PREFIX_PATH=/opt/radiance -DCMAKE_BUILD_TYPE=Release | tail -1; cmake --build /w/bld/$a -j8 | tail -2) & done; wait
chown -R $OWNER /w/bld
IN
docker run --rm --cpus $CPUS -e PLUGINS="$PLUGINS" -e OWNER=$(id -u):$(id -g) -v $W:/w -v $W/opt-radiance:/opt/radiance ubuntu:24.04 bash /w/build.sh
for a in $PLUGINS; do cp "$(find bld -name $a.so)" img/; done

cp -r opt-radiance hip/; cp -r $SRC/plugin/spechub hip/src/plugin/; cp $SRC/libr4d/*.h hip/src/libr4d/
cat > hip/Dockerfile <<'IN'
FROM docker.io/rocm/dev-ubuntu-24.04:10.1.0-full AS hip
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends cmake ninja-build g++-14
COPY opt-radiance /opt/radiance
COPY src /src
RUN cmake -S /src/plugin/spechub -B /bld -G Ninja -DCMAKE_PREFIX_PATH=/opt/radiance -DCMAKE_BUILD_TYPE=Release -DRAD_GPU_TARGETS=gfx1201 -DCMAKE_CXX_COMPILER=g++-14 \
      -DCMAKE_HIP_COMPILER=/opt/rocm/lib/llvm/bin/clang++ -DCMAKE_HIP_COMPILER_ROCM_ROOT=/opt/rocm -DCMAKE_HIP_FLAGS=--rocm-path=/opt/rocm \
 && cmake --build /bld -j4 && mkdir /out && cp "$(find /bld -name spechub.so)" /out/
FROM scratch
COPY --from=hip /out/ /
IN
docker buildx build --progress=plain -o type=local,dest=img hip > hip.log 2>&1 || { tail -40 hip.log; exit 1; }

printf 'FROM %s\nCOPY inkling2.so gemma4.so gemma4_bf16.so /opt/radiance/share/radiance/architectures/\nCOPY spechub.so /opt/radiance/share/radiance/kernels/\n' $IMG > img/Dockerfile
docker build -q -t $TAG img && ls -la img/*.so
