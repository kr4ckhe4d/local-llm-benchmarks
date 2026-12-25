#!/usr/bin/env bash
# build.sh [FOLDER]: llama.cpp 1.1.1 with the patches of https://github.com/danslo/neutrino2-vulkan (as of 2026-12-24) and faster.patch from here, for Neutrino-2 on Radeon cards.
# Needs cmake and a C++ compiler, and for a graphics card the Vulkan headers and glslc (without them it builds the version for the processor alone). neutrino.py does all of this and the
# next steps by itself. The weights are not part of it: FermionResearch/Neutrino-2 and Neutrino-2-Draft on Hugging Face (4.9 GB), converted with the
# port's convert_neutrino2_to_gguf.py (--mode packed, then --draft) into FOLDER/gguf/neutrino-2-packed.gguf and neutrino-2-draft.gguf. It needs the makers' wheel (fermion-research 0.3.x).
set -eu
H=$(cd "$(dirname "$0")" && pwd); N=${1:-/mnt/fast/neutrino2}; mkdir -p "$N/port" "$N/gguf"; cd "$N/port"
[ -d neutrino2-vulkan ] || { git clone -q https://github.com/danslo/neutrino2-vulkan; git -C neutrino2-vulkan checkout -q b2f7331; }
if [ ! -d llama.cpp ]; then
  git clone -q --depth 1 -b v1.1.1 https://github.com/ggml-org/llama.cpp; P=$N/port/neutrino2-vulkan/patches
  for p in llama.cpp-neutrino2 opt-1-merged-ops opt-2-expert-shader opt-3-native-bits opt-4-merged-bias opt-5-decoder opt-6-control-gates opt-7-parallel-attention opt-8-cache-lines opt-9-submissions opt-10-small-batches draft-head; do
    git -C llama.cpp apply "$P/$p.patch"; done
  [ "${STOCK:-}" ] || git -C llama.cpp apply "$H/faster.patch"   # STOCK=1: the port as published
fi
[ "${APPLY_ONLY:-}" ] && exit
V=ON; command -v glslc > /dev/null && echo '#include <vulkan/vulkan.h>' | c++ -E -x c++ - > /dev/null 2>&1 || { V=OFF; echo "no glslc or Vulkan headers: building for the processor alone"; }
cd llama.cpp; cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=$V -DLLAMA_BUILD_UI="${UI:-OFF}" -DLLAMA_BUILD_MTMD=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TESTS="${TESTS:-ON}" > /dev/null
[ "${TESTS:-ON}" = ON ] && t="llama-bench test-backend-ops test-chat test-reasoning-budget" || t=
cmake --build build -j "$(nproc)" --target llama-server $t
