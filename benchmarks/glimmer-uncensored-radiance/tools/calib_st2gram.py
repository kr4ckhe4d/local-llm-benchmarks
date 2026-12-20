#!/usr/bin/env python3
"""Engine calibration files (<stem>.safetensors, `hessian_upper`: f32 upper triangle packed row by row,
metadata k, rows, linears) -> the quantiser's RADGRAM2 files, gram.r0.<linear>.bin: a 32-byte header
(magic, k u32, rank u32, rows u64, domain u32, pad u32) then the full symmetric k x k f32 matrix, one
file per linear that reads the input (hard links of one write). domain 0: the inputs are bf16.
usage: st2gram.py SRC_DIR DST_DIR [--delete-src]"""
import json, os, struct, sys
import numpy as np

def convert(path, dst):
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        hdr = json.loads(f.read(n))
        meta = hdr["__metadata__"]; t = hdr["hessian_upper"]
        k = int(meta["k"]); rows = int(meta["rows"]); lins = [s for s in meta["linears"].split(",") if s]
        a, b = t["data_offsets"]
        assert (b - a) // 4 == k * (k + 1) // 2, (path, k, b - a)
        f.seek(8 + n + a)
        tri = np.fromfile(f, dtype="<f4", count=k * (k + 1) // 2)
    assert "domain" not in meta, "int8-domain Hessians are not expected here"
    full = np.zeros((k, k), dtype="<f4")
    off = 0
    for i in range(k):
        m = k - i
        full[i, i:] = tri[off:off + m]
        off += m
    # mirror the strict upper triangle into the lower
    iu = np.triu_indices(k, 1) if k <= 4096 else None
    if iu is not None:
        full[(iu[1], iu[0])] = full[iu]
    else:
        for i in range(0, k, 512):
            blk = full[i:i + 512, :]
            full[:, i:i + 512][i + 512:, :] = blk[:, i + 512:].T if i + 512 < k else 0
            # (rows below the block, these columns) = transpose of (this block's rows, columns right of it)
        # diagonal blocks: mirror inside each 512 block
        for i in range(0, k, 512):
            d = full[i:i + 512, i:i + 512]
            d[np.tril_indices(d.shape[0], -1)] = d.T[np.tril_indices(d.shape[0], -1)]
    first = None
    for lin in lins:
        out = os.path.join(dst, f"gram.r0.{lin}.bin")
        if os.path.exists(out): os.remove(out)
        if first is None:
            with open(out, "wb") as fo:
                fo.write(b"RADGRAM2" + struct.pack("<IIQII", k, 0, rows, 0, 0))
                full.tofile(fo)
            first = out
        else:
            os.link(first, out)
    return k, rows, lins

if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    delete = "--delete-src" in sys.argv
    os.makedirs(dst, exist_ok=True)
    nf = 0
    for fn in sorted(os.listdir(src)):
        if not fn.endswith(".safetensors"): continue
        p = os.path.join(src, fn)
        k, rows, lins = convert(p, dst)
        nf += 1
        print(fn, k, rows, len(lins), flush=True)
        if delete: os.remove(p)
    print("converted", nf)
