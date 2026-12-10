"""Qwen4-35B-A3B BF16 KLD reference on Modal (one H200), 2026-12-10.

The local box cannot hold the BF16 weights (112.8 GB, 105 GiB), so the base logits for kld-test.sh are made here
and copied home; every quant is then scored locally against them (benchmarks/kld-test.sh score, free).

Steps, each a separate `modal run` so nothing waits on a GPU while downloading:
  modal run modal_kld.py::download   CPU only: BF16 shards + wikitext-2 into the Volume, sha256-checked
  modal run modal_kld.py::base       H200: llama-perplexity --kl-divergence-base, 200 chunks of 512 (the protocol)
  modal volume get qwen4-bf16-kld qwen4-35B-A3B-bf16.kld ~/llama.cpp/kld/
  modal volume delete qwen4-bf16-kld  (storage bills by the GiB-month)

Chat-format reference (2026-12-10, for llama.cpp UD-Q6_K_XL against Radiance IQ6R, which only serves logprobs):
  ARGS="--only BF16/" run.sh download   the BF16 shards only
  run.sh chatref                        H200: upstream llama-server on BF16, ../chat-kld.py makes the reference
                                        (32 chat prompts, greedy 160-token answers, top-20) into /vol/chat-ref-bf16.json
  modal volume get qwen4-bf16-kld chat-ref-bf16.json ../qwen4-q6-quality/

Cost guards: the GPU function has a hard timeout; watchdog.sh stops the app on a stall or a spend cap. A call
waiting for an H200 costs nothing: Modal bills from the moment the container starts.
"""
import hashlib
import os
import subprocess
import time

import modal

VOL_NAME = "qwen4-bf16-kld"
REPO = "unsloth/Qwen4-35B-A3B-GGUF"
# Upstream ggml-org commit under the local router build (git merge-base router origin/master), so tokenisation and
# the Qwen4 graph match what the local score runs use.
LLAMA_COMMIT = "aa16847d7c"
FILES = {  # repo path -> (bytes, sha256 prefix from the HF LFS oid, 2026-12-10); stored at /vol/<repo path>
    "BF16/Qwen4-35B-A3B-BF16-00001-of-00003.gguf": (36113704416, "395c2816afa6350a"),
    "BF16/Qwen4-35B-A3B-BF16-00002-of-00003.gguf": (35736365888, "abb6e4ca93dbed61"),
    "BF16/Qwen4-35B-A3B-BF16-00003-of-00003.gguf": (40960917696, "44bd68cdb9d01892"),
    # Q8_0 only for the CUDA check (check()): same bytes as the local copy
    "Q8_0/Qwen4-35B-A3B-Q8_0-00001-of-00002.gguf": (38232743776, "6c05843b3969dfe5"),
    "Q8_0/Qwen4-35B-A3B-Q8_0-00002-of-00002.gguf": (21760487616, "537fac733dd30320"),
}
BF16 = "/vol/BF16/Qwen4-35B-A3B-BF16-00001-of-00003.gguf"
Q8 = "/vol/Q8_0/Qwen4-35B-A3B-Q8_0-00001-of-00002.gguf"
CHUNKS = 200
CTX = 512
GPU_TIMEOUT_S = 45 * 60  # load ~3-5 min + prefill of 102,400 tokens + writing 25 GB; a stall dies here at worst

app = modal.App("qwen4-bf16-kld")
vol = modal.Volume.from_name(VOL_NAME, create_if_missing=True)

dl_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("curl", "unzip")
    .pip_install("huggingface_hub[hf_xet]==1.*")
)

gpu_image = (
    modal.Image.from_registry("nvidia/cuda:12.8.1-devel-ubuntu24.04", add_python="3.12")
    .apt_install("git", "cmake", "build-essential", "libssl-dev")
    .run_commands(
        "git clone https://github.com/ggml-org/llama.cpp /llama",
        f"cd /llama && git checkout {LLAMA_COMMIT}",
        # sm_90 only (H200); static so the binary needs nothing but the driver. Linked against the CUDA stubs.
        "cd /llama && cmake -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=90 -DBUILD_SHARED_LIBS=OFF "
        "-DLLAMA_CURL=OFF -DCMAKE_EXE_LINKER_FLAGS=-Wl,--allow-shlib-undefined "
        "&& cmake --build build -j 32 --target llama-perplexity llama-server",
    )
    .add_local_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chat-kld.py"), "/chat-kld.py")
)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


@app.function(image=dl_image, volumes={"/vol": vol}, cpu=4, memory=8192, timeout=3 * 3600)
def download(only: str = ""):
    from huggingface_hub import hf_hub_download

    for name, (size, sha) in FILES.items():
        if not name.startswith(only):
            continue
        dst = f"/vol/{name}"
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(dst) and os.path.getsize(dst) == size:
            log("have", name)
        else:
            t = time.time()
            p = hf_hub_download(REPO, name, local_dir="/vol/dl")
            os.replace(p, dst)
            log(f"downloaded {name} in {time.time() - t:.0f} s ({size / (time.time() - t) / 1e6:.0f} MB/s)")
        h = hashlib.sha256()
        with open(dst, "rb") as f:
            while b := f.read(64 << 20):
                h.update(b)
        assert h.hexdigest().startswith(sha), f"{name}: sha256 {h.hexdigest()} != {sha}"
        log("sha256 ok", name)
        vol.commit()
    if not os.path.exists("/vol/wiki.test.raw"):
        subprocess.run(
            "cd /tmp && curl -sSfL -o w.zip https://huggingface.co/datasets/ggml-org/ci/resolve/main/wikitext-2-raw-v1.zip"
            " && unzip -oq w.zip && cp wikitext-2-raw/wiki.test.raw /vol/",
            shell=True, check=True,
        )
    subprocess.run("ls -la /vol /vol/BF16 /vol/Q8_0; sha256sum /vol/wiki.test.raw", shell=True)
    vol.commit()


def perplexity(args, logpath):
    """llama-perplexity with output streamed raw (the watchdog judges a stall by output arriving); returns rc."""
    cmd = ["/llama/build/bin/llama-perplexity", "-f", "/vol/wiki.test.raw", "-c", str(CTX), "--chunks", str(CHUNKS),
           "-ngl", "99", "-lm", "none", "-t", "8"] + args
    log("run:", " ".join(cmd))
    t = time.time()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    with open(logpath, "wb") as lf:
        while b := os.read(p.stdout.fileno(), 4096):
            os.write(1, b)
            lf.write(b)
    rc = p.wait()
    log(f"llama-perplexity rc={rc} after {time.time() - t:.0f} s")
    return rc


def check_files(prefix):
    for name, (size, _) in FILES.items():
        if name.startswith(prefix):
            assert os.path.getsize(f"/vol/{name}") == size, f"{name} missing or short: run download first"


@app.function(image=gpu_image, gpu="H200", volumes={"/vol": vol}, cpu=8, memory=32768, timeout=GPU_TIMEOUT_S)
def base():
    subprocess.run("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv", shell=True)
    check_files("BF16/")
    out = "/vol/qwen4-35B-A3B-bf16.kld"
    rc = perplexity(["-m", BF16, "--kl-divergence-base", out], "/vol/base.log")
    if rc == 0:
        log("kld file", os.path.getsize(out), "bytes")
    vol.commit()
    if rc != 0:
        raise SystemExit(rc)


@app.function(image=gpu_image, gpu="H200", volumes={"/vol": vol}, cpu=8, memory=32768, timeout=GPU_TIMEOUT_S)
def check():
    """2026-12-10: local (ROCm) Q8_0 scored KLD 0.0258 / 93.6% top-1 against the CUDA BF16 base, about what Q6 scored.
    Same Q8_0 bytes on CUDA against a fresh CUDA BF16 base in one container: ~0.002 => the gap is the local build;
    ~0.025 => it is in the CUDA reference run."""
    subprocess.run("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv", shell=True)
    check_files("")
    out = "/tmp/bf16.kld"  # container disk; the file is not kept
    rc = perplexity(["-m", BF16, "--kl-divergence-base", out], "/vol/check-base.log")
    if rc == 0:
        rc = perplexity(["-m", Q8, "--kl-divergence-base", out, "--kl-divergence"], "/vol/check-q8.log")
    vol.commit()
    if rc != 0:
        raise SystemExit(rc)


@app.function(image=gpu_image, gpu="H200", volumes={"/vol": vol}, cpu=8, memory=32768, timeout=GPU_TIMEOUT_S)
def chatref():
    """BF16 chat-format reference for ../chat-kld.py at top-20 (Radiance serves at most 20 alternatives)."""
    subprocess.run("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv", shell=True)
    check_files("BF16/")
    env = dict(os.environ, K="20", BIN="/llama/build/bin/llama-server", MODELS="/vol/BF16", LOGDIR="/vol",
               FLAGS="-ngl 99 -np 1 -c 8192 -fa on")
    log("run: /llama/build/bin/llama-server under chat-kld.py, BF16")
    t = time.time()
    rc = subprocess.run(["python3", "/chat-kld.py", "run", "qwen4-BF16", os.path.basename(BF16),
                         "/vol/chat-ref-bf16.json"], env=env).returncode
    log(f"chat-kld rc={rc} after {time.time() - t:.0f} s")
    subprocess.run("tail -5 /vol/chat-kld-*.log", shell=True)
    vol.commit()
    if rc != 0:
        raise SystemExit(rc)


@app.function(image=dl_image, volumes={"/vol": vol}, cpu=2, memory=2048, timeout=1800)
def blockhash(path: str = "Q8_0/Qwen4-35B-A3B-Q8_0-00001-of-00002.gguf", block_mib: int = 256):
    """sha256 of each block of a Volume file, to find which bytes differ from the local copy (2026-12-10: the local
    Q8_0 shard 1 has the same size and the same first 32 MiB as HF's, but a different sha256)."""
    out = []
    with open(f"/vol/{path}", "rb") as f:
        i = 0
        while b := f.read(block_mib << 20):
            out.append(f"{i} {hashlib.sha256(b).hexdigest()}")
            i += 1
    print("\n".join(out))


@app.function(image=dl_image, volumes={"/vol": vol}, cpu=1, memory=1024, timeout=600)
def rangehash(ranges: str, path: str = "Q8_0/Qwen4-35B-A3B-Q8_0-00001-of-00002.gguf"):
    """sha256 of byte ranges "name:start:end,..." of a Volume file (per-tensor comparison with the local copy)."""
    with open(f"/vol/{path}", "rb") as f:
        for r in ranges.split(","):
            name, a, b = r.split(":")
            f.seek(int(a))
            print(name, hashlib.sha256(f.read(int(b) - int(a))).hexdigest())
