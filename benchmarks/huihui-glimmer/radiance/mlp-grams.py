#!/usr/bin/env python3
"""calib.sh's recordings of the MLP inputs -> RADGRAM2 under the names rad-convert looks up, each recording deleted once converted. The full matrices take 86 GiB:
47 GB more than the recordings, so it needs that much free (the first build's copy on the NVMe and gram-attn/ can go first). ON_ROOT=1 puts those of the
down projections of layers 26-51 (39 GiB) on / instead, with links beside the rest."""
import os, shutil, sys
from concurrent.futures import ProcessPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/../../glimmer-uncensored-radiance/tools")
from calib_st2gram import convert
C = "/mnt/fast/huihui-glimmer-calib"; P = "model.language_model.layers"; G = C + "/gram"; S = os.path.expanduser("~/radiance-models/huihui-glimmer-tmp/gram-down") if os.environ.get("ON_ROOT") else G

def one(job):
    l, kind = job; src = f"{C}/st/{P}.{l}." + ("pre_feedforward" if kind == "gate_up" else "mlp.down_proj") + ".input.safetensors"
    dst = S if kind == "down" and l >= 26 else G; name = f"gram.r0.blk.{l}.ffn_{kind}.bin"
    if os.path.exists(f"{G}/{name}"): return name
    k, rows, lins = convert(src, dst); assert rows == 42914 and k == (6656 if kind == "gate_up" else 19968), (src, k, rows)
    first = lins[0]; os.rename(f"{dst}/gram.r0.{first}.bin", f"{dst}/{name}")
    for x in lins[1:]: os.remove(f"{dst}/gram.r0.{x}.bin")
    if S != G and dst == S: os.symlink(f"{S}/{name}", f"{G}/{name}")
    os.remove(src); return name

if __name__ == "__main__":
    os.makedirs(G, exist_ok=True); os.makedirs(S, exist_ok=True)
    free = shutil.disk_usage(C).free / 1e9; need = 60 if S == G else 12 + 23   # 8 to 12 GB stay free
    if free < need: sys.exit(f"FAILED: {free:.0f} GB free on the NVMe, needs {need}")
    a = [(l, k) for l in range(26) for k in ("gate_up", "down")] + [(l, "gate_up") for l in range(26, 52)]; b = [(l, "down") for l in range(26, 52)]
    with ProcessPoolExecutor(1) as x, ProcessPoolExecutor(1) as y:
        done = list(x.map(one, a)) + list(y.map(one, b))
    print(len(done), "MLP calibration files ready", flush=True)
