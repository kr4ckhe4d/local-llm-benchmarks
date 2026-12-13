#!/usr/bin/env bash
# On an AMD Developer Cloud MI300X droplet (ROCm image): upstream llama.cpp at the Modal commit plus eq4.patch,
# built for gfx942, the UD-IQ4_XS shards from Hugging Face (sha256-checked), and the eval's Python deps.
# Run from the folder rsynced to the droplet: ./remote-setup.sh
set -eu
cd "$(dirname "$0")"
LLAMA_COMMIT=aa16847d7c
export DEBIAN_FRONTEND=noninteractive
command -v cmake >/dev/null || { apt-get update -q && apt-get install -yq cmake git build-essential libssl-dev python3-venv; }
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH=$HOME/.local/bin:$PATH
uv venv -q --python 3.12 .venv && uv pip install -q --python .venv/bin/python math-verify pyarrow "huggingface_hub[hf_xet]==1.*"

if [[ ! -x llama/build/bin/llama-server ]]; then
  [[ -d llama ]] || git clone -q https://github.com/ggml-org/llama.cpp llama
  git -C llama checkout -q $LLAMA_COMMIT
  git -C llama diff --quiet && git -C llama apply ../eq4.patch
  HIPCXX=/opt/rocm/lib/llvm/bin/clang HIP_PATH=/opt/rocm cmake -S llama -B llama/build -DGGML_HIP=ON \
      -DGPU_TARGETS=gfx942 -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF
  cmake --build llama/build -j "$(nproc)" --target llama-server
fi

mkdir -p model
.venv/bin/python - <<'E'
import hashlib, os
from huggingface_hub import hf_hub_download
SHARDS = {
    "UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf": "9ac1d6d207656af457571f7acd06896f0af1a71c40cd14ea1c99d2c1d2bd1832",
    "UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf": "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4",
}
for f, sha in SHARDS.items():
    p = hf_hub_download("unsloth/Qwen4-35B-A3B-GGUF", f, local_dir="model")
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 24), b""):
            h.update(b)
    assert h.hexdigest() == sha, f"{f}: sha256 mismatch"
    print(f, "sha256 OK", flush=True)
E
rocm-smi --showproductname | grep -i "card series" || true
echo "setup done"
