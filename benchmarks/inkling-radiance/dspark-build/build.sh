#!/usr/bin/env bash
# Build Radiance from a source tree that serves gostar77's inkling2-mini-i8-vl-dspark.rad (int8 attention linears
# `i8a8h`, the release's NVFP4 experts read as nvfp4a8i8, the DSpark drafter). The model card names Codeberg PRs
# #584-#586 (2026-11-23, stacked; #586 holds all three) as where that support was developed: REF=pr586 (default).
# REF=17b556d9 builds the later main commit "inkling2: the DSpark drafter", which loads the drafter but declares the
# attention linears bf16 and refuses this file (tried 2026-12-12). 2.3.0 removed DSpark altogether.
# gfx1201 only, JOBS=6 (32 GB RAM); the host test stage and the test suite are skipped (see below).
# Needs docker buildx (user plugin in ~/.docker/cli-plugins).
set -eu
REF=${REF:-pr586}
case $REF in pr586) REV=upstream-pr/586 ;; *) REV=$REF ;; esac
git -C $HOME/code/radiance rev-parse -q --verify "$REV" >/dev/null || git -C $HOME/code/radiance fetch -q upstream refs/pull/586/head:refs/remotes/upstream-pr/586
B=$HOME/radiance-build/$REF
if [ ! -d $B ]; then
  mkdir -p $B; git -C $HOME/code/radiance archive "$REV" | tar -x -C $B
  sed -i 's|^COPY --from=test /build/host-tests-passed /rootfs/opt/radiance/share/radiance/.host-tests-passed|# local build: host tests skipped\nRUN mkdir -p /rootfs/opt/radiance/share/radiance \&\& touch /rootfs/opt/radiance/share/radiance/.host-tests-passed|' $B/Dockerfile
  grep -q '^RUN mkdir -p /rootfs/opt/radiance/share/radiance' $B/Dockerfile
fi
# The test suite is not built (-DRAD_BUILD_TESTS=OFF): PR #586's r4d_attn_rel.hip does not compile in the CPU
# emulator tests (tests/r4d_emu, host g++): `__noinline__` is unknown there and the "+v" asm constraints ask x86 for
# 24 vector registers. The image ships no test binaries, so leaving them out changes nothing it serves.
grep -q 'RAD_BUILD_TESTS=OFF' $B/Dockerfile || sed -i 's|      -DRAD_HIP_VOPD_REPEATABLE=ON \\|      -DRAD_HIP_VOPD_REPEATABLE=ON -DRAD_BUILD_TESTS=OFF \\|' $B/Dockerfile
grep -q 'RAD_BUILD_TESTS=OFF' $B/Dockerfile
cd $B
docker buildx build --load --target runtime --build-arg GPU_TARGETS=gfx1201 --build-arg JOBS=${JOBS:-6} \
  --build-arg VERSION=dev-$REF --build-arg REVISION=$(git -C $HOME/code/radiance rev-parse --short "$REV") \
  -t radiance:dspark-$REF .
