#!/usr/bin/env python3
"""The math battery on one big GPU, one llama-server per arm, arms one after another, each arm
run once per seed by eq4-eval.py (the seeds at the same time). Run in the folder remote-setup.sh prepared:

  nohup .venv/bin/python remote-battery.py --limit 6 --seeds 1 > smoke.out 2>&1 &
  nohup .venv/bin/python remote-battery.py > battery.out 2>&1 &

Rows go to runs/ as they finish; a rerun resumes. Quality only: tok/s from here is not reported.
"""
import argparse, os, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = f"{HERE}/model/UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
# name, k, LLAMA_MOE_NORM_K (0 = stock renormalisation over the k chosen experts), port
ARMS = [("k8", 8, 0, 8181), ("k16eq4", 16, 8, 8183), ("k16", 16, 0, 8182)]
MAXTOK = 24576


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--seeds", default="1,2")
    ap.add_argument("--np-per-seed", type=int, default=24)
    ap.add_argument("--arms", default=",".join(a[0] for a in ARMS))
    args = ap.parse_args()
    seeds = [int(s) for s in args.seeds.split(",")]
    arms = [a for a in ARMS if a[0] in args.arms.split(",")]
    n_slots = args.np_per_seed * len(seeds)
    tag = f"-pilot{args.limit}" if args.limit else ""
    os.makedirs(f"{HERE}/runs", exist_ok=True)
    os.makedirs(f"{HERE}/logs", exist_ok=True)

    # one arm at a time: llama-servers sharing one GPU slow each other down a lot
    for name, k, nk, port in arms:
        cmd = [f"{HERE}/llama/build/bin/llama-server", "-m", MODEL, "-ngl", "99", "--fit", "off", "-fa", "on",
               "-c", str(n_slots * (MAXTOK + 1024)), "-np", str(n_slots), "-ub", "512", "-b", "2048",
               "--override-kv", f"qwen4exp.expert_used_count=int:{k}", "--port", str(port)]
        logpath = f"{HERE}/logs/server-{name}{tag}.log"
        server = subprocess.Popen(cmd, env=dict(os.environ, LLAMA_MOE_NORM_K=str(nk)),
                                  stdout=open(logpath, "w"), stderr=subprocess.STDOUT)
        t0 = time.time()
        while True:
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3)
                break
            except Exception:
                if server.poll() is not None or time.time() - t0 > 1800:
                    subprocess.run(["tail", "-30", logpath])
                    sys.exit(f"{name}: server did not start")
                time.sleep(3)
        log(name, "k", k, "norm_k", nk, "ready in", round(time.time() - t0), "s")

        clients = []
        for seed in seeds:
            out = f"{HERE}/runs/{name}-high-s{seed}{tag}.jsonl"
            cmd = [f"{HERE}/.venv/bin/python", "-I", f"{HERE}/eq4-eval.py", "run", "--label", name, "--out", out,
                   "--seed", str(seed), "--parallel", str(args.np_per_seed), "--port", str(port),
                   "--max-tokens", str(MAXTOK), "--limit", str(args.limit)]
            clients.append((seed, out, subprocess.Popen(cmd, env=dict(os.environ, EQ4_DATA=f"{HERE}/data"),
                                                         stdout=open(out + ".log", "a"), stderr=subprocess.STDOUT)))
        while any(c[2].poll() is None for c in clients):
            time.sleep(60)
            done = []
            for seed, out, p in clients:
                n = sum(1 for _ in open(out)) if os.path.exists(out) else 0
                done.append(f"{name}/s{seed}:{n}{'' if p.poll() is None else '*'}")
            log("rows", " ".join(done))
        server.terminate()
        server.wait()
        for seed, out, p in clients:
            log(name, seed, "exit", p.returncode)
            subprocess.run(["tail", "-6", out + ".log"])
    log("all done")


if __name__ == "__main__":
    main()
