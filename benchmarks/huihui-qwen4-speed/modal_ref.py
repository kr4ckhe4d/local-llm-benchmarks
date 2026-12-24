"""BF16 reference of huihui's uncensored Qwen4-35B-A3B for ../chat-kld.py, on Modal (one H200), 2026-12-24; ../qwen4-bf16-kld/modal_kld.py made the regular model's.

The BF16 GGUF is huihui's own (its third part, the n-gram table, is byte for byte unsloth's). Same llama.cpp commit and flags as for the regular model.
  ref.sh      both steps under ../run-modal.sh's watchdog (spend cap, stall check), then fetches the reference and deletes the Volume
"""
import hashlib, os, subprocess, time

import modal

REPO, DIR = "huihui-ai/Huihui-Qwen4-35B-A3B-abliterated-GGUF", "unsloth/BF16"
FILES = {"Qwen4-35B-A3B-BF16-00001-of-00003.gguf": (36113704416, "764b54cd40f49956"), "Qwen4-35B-A3B-BF16-00002-of-00003.gguf": (35736365888, "eb7e3cdd951d8e01"),
         "Qwen4-35B-A3B-BF16-00003-of-00003.gguf": (40960917696, "44bd68cdb9d01892")}  # bytes, sha256 (first 16 digits) from the HF LFS oids of 2026-12-24
app = modal.App("huihui-qwen4-ref"); vol = modal.Volume.from_name("huihui-qwen4-ref", create_if_missing=True)
dl_image = modal.Image.debian_slim(python_version="3.12").pip_install("huggingface_hub[hf_xet]==1.*")
gpu_image = (
    modal.Image.from_registry("nvidia/cuda:12.8.1-devel-ubuntu24.04", add_python="3.12")
    .apt_install("git", "cmake", "build-essential", "libssl-dev")
    .run_commands(
        "git clone https://github.com/ggml-org/llama.cpp /llama",
        "cd /llama && git checkout aa16847d7c",
        # sm_90 only (H200); static so the binary needs nothing but the driver. Linked against the CUDA stubs.
        "cd /llama && cmake -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=90 -DBUILD_SHARED_LIBS=OFF "
        "-DLLAMA_CURL=OFF -DCMAKE_EXE_LINKER_FLAGS=-Wl,--allow-shlib-undefined "
        "&& cmake --build build -j 32 --target llama-perplexity llama-server",
    )
    .add_local_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chat-kld.py"), "/chat-kld.py")
)


def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)


@app.function(image=dl_image, volumes={"/vol": vol}, cpu=4, memory=8192, timeout=3 * 3600)
def download():
    from huggingface_hub import hf_hub_download

    for name, (size, sha) in FILES.items():
        t = time.time(); os.replace(hf_hub_download(REPO, f"{DIR}/{name}", local_dir="/vol/dl"), f"/vol/{name}")
        log(f"downloaded {name} in {time.time() - t:.0f} s"); h = hashlib.sha256()
        with open(f"/vol/{name}", "rb") as f:
            while b := f.read(64 << 20): h.update(b)
        assert os.path.getsize(f"/vol/{name}") == size and h.hexdigest().startswith(sha), f"{name}: {h.hexdigest()}"
        log("sha256 ok", name); vol.commit()


@app.function(image=gpu_image, gpu="H200", volumes={"/vol": vol}, cpu=8, memory=32768, timeout=45 * 60)
def chatref():
    subprocess.run("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv", shell=True)
    env = dict(os.environ, K="20", BIN="/llama/build/bin/llama-server", MODELS="/vol", LOGDIR="/vol", FLAGS="-ngl 99 -np 1 -c 8192 -fa on")
    log("run: /llama/build/bin/llama-server under chat-kld.py, BF16"); t = time.time()
    rc = subprocess.run(["python3", "/chat-kld.py", "run", "huihui-qwen4-BF16", next(iter(FILES)), "/vol/chat-ref-bf16.json"], env=env).returncode
    log(f"chat-kld rc={rc} after {time.time() - t:.0f} s"); subprocess.run("tail -5 /vol/chat-kld-*.log", shell=True); vol.commit()
    if rc: raise SystemExit(rc)
