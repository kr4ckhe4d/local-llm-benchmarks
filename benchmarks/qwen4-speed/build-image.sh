#!/usr/bin/env bash
# Makes the image radiance:qwen4-deep-chains = stilldeadcode/radiance:2.13.0 with two files changed for Qwen4-35B-A3B:
#   the kernel library (patch-libr4d.py: one compare; nothing is compiled): the recurrent layers' matrix kernel keeps the form that waits on the card, 3.4% a step;
#   the model's plugin (deep-chain.patch: one condition): with more than 7 drafts allowed, steps of up to 7 drafts keep the kernel that does the recurrent layers'
#   convolution and update in one, 0.4 ms a step. Any other release is refused. SRC is a Radiance checkout with the tag v2.13.0. No ROCm; about three minutes (most of it apt).
set -eu
IMG=stilldeadcode/radiance:2.13.0; TAG=${TAG:-radiance:qwen4-deep-chains}; SRC=${SRC:-$HOME/code/radiance}; SHARE=/opt/radiance/share/radiance
D=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d -p "${TMP_ON:-/mnt/fast}" qwen4-image.XXXXXX); trap 'rm -rf "$W"' EXIT; mkdir "$W/src" "$W/opt" "$W/img"
git -C "$SRC" rev-parse -q --verify 'v2.13.0^{commit}' >/dev/null || { echo "$SRC has no tag v2.13.0"; exit 1; }
cid=$(docker create $IMG); for f in include lib; do docker cp -q "$cid:/opt/radiance/$f" "$W/opt/$f"; done; docker cp -q "$cid:$SHARE/kernels/libr4d.so" "$W/in.so"; docker rm "$cid" >/dev/null
python3 "$D/patch-libr4d.py" "$W/in.so" "$W/img/libr4d.so"
git -C "$SRC" archive v2.13.0 arch/qwen4exp_fp8 | tar -x -C "$W/src"
patch "$W/opt/include/radiance/arch/rad_block_gdn_q.h" < "$D/deep-chain.patch"     # arch/common/rad_block_gdn_q.h as the image installs it; the plugin compiles it in
cat > "$W/build.sh" <<'IN'
set -e; export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null && apt-get install -y -qq --no-install-recommends g++ cmake make >/dev/null
cmake -S /w/src/arch/qwen4exp_fp8 -B /w/bld -DCMAKE_PREFIX_PATH=/opt/radiance -DCMAKE_BUILD_TYPE=Release | tail -2
cmake --build /w/bld -j8 | tail -3; chown -R --reference=/w/src /w/bld
IN
docker run --rm -v "$W:/w" -v "$W/opt:/opt/radiance:ro" ubuntu:24.04 bash /w/build.sh
cp "$W/bld/radiance_home/architectures/qwen4exp_fp8.so" "$W/img/"
printf 'FROM %s\nCOPY libr4d.so %s/kernels/libr4d.so\nCOPY qwen4exp_fp8.so %s/architectures/qwen4exp_fp8.so\n' $IMG $SHARE $SHARE > "$W/img/Dockerfile"; docker build -q -t "$TAG" "$W/img"
