"""A chat-kld.py reference from a GGUF too big for this PC, made on one Modal H200 (2026-12-10).

Generalises qwen4-bf16-kld/modal_kld.py's chatref step to any single-file GGUF on Hugging Face: the H200 serves it
with upstream llama-server and chat-kld.py writes the reference (32 chat prompts, greedy answers, top-K logprobs);
every local file is then scored against it at home (chat-kld.py run ... --ref).

  modal run modal_chatref.py::download --repo R --file F --sha SHA   CPU only, into the Volume, sha256-checked
  modal run modal_chatref.py::chatref --file F --label L [--k 20] [--kwargs JSON]
  modal volume get chatref-tmp chat-ref.json OUT.json
  modal volume delete chatref-tmp     (storage bills by the GiB-month)

run-chatref.sh runs these under a spend/stall watchdog. --kwargs is the chat template's kwargs (default
{"enable_thinking": false}; Inkling takes {"reasoning_effort": 0}).
"""
import hashlib
import os
import subprocess
import time

import modal

VOL_NAME = "chatref-tmp"
# Upstream ggml-org commit under the local router build (as in qwen4-bf16-kld/modal_kld.py): it has the Inkling
# loop fix (690b87d88) and Qwen4.
LLAMA_COMMIT = "aa16847d7c"
GPU_TIMEOUT_S = 45 * 60

app = modal.App("chatref")
vol = modal.Volume.from_name(VOL_NAME, create_if_missing=True)

dl_image = modal.Image.debian_slim(python_version="3.12").pip_install("huggingface_hub[hf_xet]==1.*")

gpu_image = (
    modal.Image.from_registry("nvidia/cuda:12.8.1-devel-ubuntu24.04", add_python="3.12")
    .apt_install("git", "cmake", "build-essential", "libssl-dev")
    .run_commands(
        "git clone https://github.com/ggml-org/llama.cpp /llama",
        f"cd /llama && git checkout {LLAMA_COMMIT}",
        "cd /llama && cmake -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=90 -DBUILD_SHARED_LIBS=OFF "
        "-DLLAMA_CURL=OFF -DCMAKE_EXE_LINKER_FLAGS=-Wl,--allow-shlib-undefined "
        "&& cmake --build build -j 32 --target llama-server",
    )
    .add_local_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat-kld.py"), "/chat-kld.py")
)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


@app.function(image=dl_image, volumes={"/vol": vol}, cpu=4, memory=8192, timeout=3 * 3600)
def download(repo: str, file: str, sha: str):
    from huggingface_hub import hf_hub_download

    dst = f"/vol/{os.path.basename(file)}"
    if not os.path.exists(dst):
        t = time.time()
        p = hf_hub_download(repo, file, local_dir="/vol/dl")
        os.replace(p, dst)
        log(f"downloaded {file} in {time.time() - t:.0f} s ({os.path.getsize(dst) / (time.time() - t) / 1e6:.0f} MB/s)")
    h = hashlib.sha256()
    with open(dst, "rb") as f:
        while b := f.read(64 << 20):
            h.update(b)
    assert h.hexdigest() == sha, f"{file}: sha256 {h.hexdigest()} != {sha}"
    log("sha256 ok", file)
    vol.commit()


@app.function(image=gpu_image, gpu="H200", volumes={"/vol": vol}, cpu=8, memory=32768, timeout=GPU_TIMEOUT_S)
def chatref(file: str, label: str, k: int = 20, kwargs: str = '{"enable_thinking": false}'):
    subprocess.run("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv", shell=True)
    name = os.path.basename(file)
    assert os.path.exists(f"/vol/{name}"), f"/vol/{name} missing: run download first"
    env = dict(os.environ, K=str(k), BIN="/llama/build/bin/llama-server", MODELS="/vol", LOGDIR="/vol",
               FLAGS="-ngl 99 -np 1 -c 8192 -fa on", TEMPLATE_KWARGS=kwargs)
    log(f"run: /llama/build/bin/llama-server under chat-kld.py, {name}")
    t = time.time()
    rc = subprocess.run(["python3", "/chat-kld.py", "run", label, name, "/vol/chat-ref.json"], env=env).returncode
    log(f"chat-kld rc={rc} after {time.time() - t:.0f} s")
    subprocess.run("tail -5 /vol/chat-kld-*.log", shell=True)
    vol.commit()
    if rc != 0:
        raise SystemExit(rc)
