#!/usr/bin/env python3
"""Several coding sessions at once: parallel.py HOST OUTDIR NAME (MODEL in the environment, default qwen4). Replays the saved runs 1, 1+2 and 1+2+3 (../mistral5-nano/radiance/
replay-bench.py, 24 replies of up to 400 tokens each) side by side; prints all tokens over the wall time and what one session writes at. ROUNDS repeats it (default 1)."""
import json, os, subprocess, sys, time
from pathlib import Path

HOST, OUT, NAME = sys.argv[1], Path(sys.argv[2]), sys.argv[3]; R = Path(__file__).resolve().parent.parent / "mistral5-nano/radiance/replay-bench.py"
for n in (1, 2, 3):
    for k in range(int(os.environ.get("ROUNDS", 1))):
        fs = [OUT / f"par-{NAME}-{n}-{i}.json" for i in range(1, n + 1)]; t = time.time()
        ps = [subprocess.Popen([sys.executable, str(R), "--host", HOST, "--model", os.environ.get("MODEL", "qwen4"), "--rep", str(i), "--effort", "high", "--json", str(f)], stdout=subprocess.DEVNULL) for i, f in enumerate(fs, 1)]
        if any(p.wait() for p in ps): sys.exit("a replay failed")
        js = [json.loads(f.read_text()) for f in fs]; wall = time.time() - t; gen = sum(j["gen"] for j in js); dec = sum(j["decode_s"] for j in js)
        warm = [r["ttft"] for j in js for r in j["rows"] if r["turn"]]
        print(f"{n} at once: {gen:6} tokens in {wall:5.1f} s = {gen / wall:6.1f} tok/s in all, waits included; one session writes at {gen / dec:6.1f}; first token of a follow-up {sum(warm) / len(warm):.2f} s", flush=True)
