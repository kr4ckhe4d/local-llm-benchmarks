# Scan every bf16/f32/f16 plane of a .rad for NaN/inf and (BIG=x) finite values above x. Usage: python3 nanscan.py DIR FILE.rad, where DIR holds rad-info --planes '*' (iq8r-planes.txt) and rad-info -v (iq8r-tensors.txt) listings.
import re, sys, os, numpy as np
S, F = sys.argv[1], sys.argv[2]; BIG = float(os.environ.get("BIG", "inf"))
size = {}
for l in open(f"{S}/iq8r-planes.txt"):
    p = l.split()
    if len(p) == 3 and p[0].isdigit(): size[int(p[0])] = int(p[1])
todo = []; cur = None
for l in open(f"{S}/iq8r-tensors.txt"):
    m = re.match(r"^\s{6}(\S+)\s+(\S+)\s.*@(\d+)", l)
    if m and not l.strip().startswith("plane"):
        cur = m.group(1)
        if m.group(2) in ("bf16", "f32"): todo.append((cur, "w", m.group(2), int(m.group(3))))
        continue
    m = re.match(r"^\s+plane\s+(\S+)\s+(\S+)\s.*@(\d+)", l)
    if m and m.group(2) in ("bf16", "f32", "f16"): todo.append((cur, m.group(1), m.group(2), int(m.group(3))))
mm = np.memmap(F, dtype=np.uint8, mode="r")
bad = 0; scanned = 0
for name, plane, dt, off in todo:
    n = size.get(off)
    if not n: continue
    raw = mm[off:off + n]
    if dt == "bf16": x = (raw.view(np.uint16).astype(np.uint32) << 16).view(np.float32)
    elif dt == "f16": x = raw.view(np.float16).astype(np.float32)
    else: x = raw.view(np.float32)
    scanned += n
    nf = int((~np.isfinite(x)).sum())
    big = float(np.nanmax(np.abs(x[np.isfinite(x)]))) if np.isfinite(x).any() else float("nan")
    if BIG < float("inf"):
        nb = int((np.abs(x[np.isfinite(x)]) > BIG).sum())
        if nb:
            idx = np.where(np.abs(np.nan_to_num(x)) > BIG)[0]
            print(f"BIG {name} {plane} {dt}: {nb} of {x.size} above {BIG:g}, max {big:.3g}, first at {idx[:6].tolist()}", flush=True)
    if nf:
        bad += 1; idx = np.where(~np.isfinite(x))[0]
        print(f"{name} {plane} {dt}: {nf} non-finite of {x.size}, first at {idx[:5].tolist()}, max finite {big:.3g}")
print(f"scanned {len(todo)} planes, {scanned/2**30:.2f} GiB; {bad} with NaN/inf")
