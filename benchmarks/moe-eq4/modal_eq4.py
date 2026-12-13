"""MoE expert count k and Eq. 4 (arXiv:2612.13386) on Qwen4-35B-A3B UD-IQ4_XS: the math battery on one Modal H200.

Upstream llama.cpp at LLAMA_COMMIT plus eq4.patch (LLAMA_MOE_NORM_K, the same change as the local build-eq4).
One llama-server per arm on the same GPU, the Engram shard on the CPU (mmap, shared page cache). Each arm runs
eq4-eval.py once per seed; rows go to the Volume as they finish, so a stopped run resumes.

  modal run modal_eq4.py::download                         CPU only, both shards into the Volume, sha256-checked
  modal run modal_eq4.py::battery --limit 6 --seeds 1      smoke test
  modal run modal_eq4.py::battery                          all arms, seeds 1 and 2
  modal volume get moe-eq4 runs ./runs-h200
  modal volume delete moe-eq4                              (storage bills by the GiB-month)

Quality only: tok/s from here is not comparable with the local cards and is not reported.
"""
import hashlib
import os
import subprocess
import threading
import time

import modal

HERE = os.path.dirname(os.path.abspath(__file__))
VOL_NAME = "moe-eq4"
LLAMA_COMMIT = "aa16847d7c"
REPO = "unsloth/Qwen4-35B-A3B-GGUF"
SHARDS = {
    "UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf": "9ac1d6d207656af457571f7acd06896f0af1a71c40cd14ea1c99d2c1d2bd1832",
    "UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf": "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4",
}
# name, k, LLAMA_MOE_NORM_K (0 = stock renormalisation over the k chosen experts), port
ARMS = [("k8", 8, 0, 8181), ("k16", 16, 0, 8182), ("k16eq4", 16, 8, 8183)]
MAXTOK = 24576
GPU_TIMEOUT_S = 3 * 3600

app = modal.App("moe-eq4")
vol = modal.Volume.from_name(VOL_NAME, create_if_missing=True)

dl_image = modal.Image.debian_slim(python_version="3.12").pip_install("huggingface_hub[hf_xet]==1.*")

gpu_image = (
    modal.Image.from_registry("nvidia/cuda:12.8.1-devel-ubuntu24.04", add_python="3.12")
    .apt_install("git", "cmake", "build-essential", "libssl-dev")
    .pip_install("math-verify", "pyarrow")
    .add_local_file(os.path.join(HERE, "eq4.patch"), "/eq4.patch", copy=True)
    .run_commands(
        "git clone https://github.com/ggml-org/llama.cpp /llama",
        f"cd /llama && git checkout {LLAMA_COMMIT} && git apply /eq4.patch",
        "cd /llama && cmake -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=90 -DBUILD_SHARED_LIBS=OFF "
        "-DLLAMA_CURL=OFF -DCMAKE_EXE_LINKER_FLAGS=-Wl,--allow-shlib-undefined "
        "&& cmake --build build -j 32 --target llama-server",
    )
    .add_local_file(os.path.join(HERE, "eq4-eval.py"), "/eq4/eq4-eval.py")
    .add_local_dir(os.path.expanduser("~/.cache/eq4-data"), "/eq4/data", ignore=["**/.cache/**", "**/.gitattributes"])
)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


@app.function(image=dl_image, volumes={"/vol": vol}, cpu=4, memory=8192, timeout=2 * 3600)
def download():
    from huggingface_hub import hf_hub_download
    for f, sha in SHARDS.items():
        p = f"/vol/{f}"
        if not (os.path.exists(p) and os.path.getsize(p) > 0):
            log("download", f)
            hf_hub_download(REPO, f, local_dir="/vol")
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for b in iter(lambda: fh.read(1 << 24), b""):
                h.update(b)
        ok = h.hexdigest() == sha
        log(f, "sha256", "OK" if ok else f"MISMATCH {h.hexdigest()}")
        if not ok:
            os.remove(p)
            raise SystemExit(1)
    vol.commit()


@app.function(image=gpu_image, gpu="H200", volumes={"/vol": vol}, cpu=12, memory=49152, timeout=GPU_TIMEOUT_S)
def battery(limit: int = 0, seeds: str = "1,2", np_per_seed: int = 8):
    subprocess.run("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv", shell=True)
    seed_list = [int(s) for s in seeds.split(",")]
    n_slots = np_per_seed * len(seed_list)
    model = "/vol/" + next(iter(SHARDS))
    os.makedirs("/vol/runs", exist_ok=True)
    os.makedirs("/vol/logs", exist_ok=True)
    tag = f"-pilot{limit}" if limit else ""

    servers = []
    for name, k, nk, port in ARMS:
        env = dict(os.environ, LLAMA_MOE_NORM_K=str(nk))
        cmd = ["/llama/build/bin/llama-server", "-m", model, "-ot", "per_layer_token_embd=CPU", "-ngl", "99",
               "--fit", "off", "-fa", "on", "-c", str(n_slots * (MAXTOK + 1024)), "-np", str(n_slots),
               "-ub", "512", "-b", "2048", "--override-kv", f"qwen4exp.expert_used_count=int:{k}", "--port", str(port)]
        logf = open(f"/vol/logs/server-{name}{tag}.log", "w")
        servers.append(subprocess.Popen(cmd, env=env, stdout=logf, stderr=subprocess.STDOUT))
        log("started", name, "k", k, "norm_k", nk)
        # one at a time, so three loads do not race for host RAM
        import urllib.request
        t0 = time.time()
        while True:
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3)
                break
            except Exception:
                if servers[-1].poll() is not None or time.time() - t0 > 1200:
                    subprocess.run(f"tail -30 /vol/logs/server-{name}{tag}.log", shell=True)
                    raise SystemExit(f"{name}: server did not start")
                time.sleep(3)
        log(name, "ready in", round(time.time() - t0), "s")
        subprocess.run(f"grep -E 'n_expert_used|n_expert ' /vol/logs/server-{name}{tag}.log | head -3", shell=True)
    subprocess.run("nvidia-smi --query-gpu=memory.used --format=csv", shell=True)

    clients = []
    for name, k, nk, port in ARMS:
        for seed in seed_list:
            out = f"/vol/runs/{name}-high-s{seed}{tag}.jsonl"
            cmd = ["python", "/eq4/eq4-eval.py", "run", "--label", name, "--out", out, "--seed", str(seed),
                   "--parallel", str(np_per_seed), "--port", str(port), "--max-tokens", str(MAXTOK), "--limit", str(limit)]
            clients.append((name, seed, out, subprocess.Popen(cmd, env=dict(os.environ, EQ4_DATA="/eq4/data"),
                                                               stdout=open(out + ".log", "a"), stderr=subprocess.STDOUT)))

    while any(c[3].poll() is None for c in clients):
        time.sleep(60)
        vol.commit()
        done = []
        for name, seed, out, p in clients:
            n = sum(1 for _ in open(out)) if os.path.exists(out) else 0
            done.append(f"{name}/s{seed}:{n}{'' if p.poll() is None else '*'}")
        log("rows", " ".join(done))

    for s in servers:
        s.terminate()
    for name, seed, out, p in clients:
        log(name, seed, "exit", p.returncode)
        subprocess.run(f"tail -6 {out}.log", shell=True)
    vol.commit()
