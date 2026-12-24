"""Decodes gate|up of every layer of an IQ4R-V4 Glimmer as Radiance does (state = this row's 4-bit code and the three before it,
wrapping inside a run of 512 rows; libquant/lq_grid.cpp grid_tcq_decode) three ways: whole, as two ranks get it from the released even split,
and as they get it cut at whole runs. Counts the rows whose values differ. CPU only.
  rad-info --planes 'blk.*.ffn_gate_up.weight' model.rad > planes.txt; python3 count-wrong-rows.py model.rad planes.txt"""
import sys, collections, numpy as np
rad, planes = sys.argv[1:3]
N, K, RUN = 19968, 6656, 512          # rows of gate (and of up), columns, rows a run
P = collections.defaultdict(list)
for l in open(planes):
    off, n, name = l.split(); P[name].append((int(off), int(n)))
mm = np.memmap(rad, np.uint8, "r")
def decode(codes, lut):               # codes [rows, cols] u8 nibbles, rows a multiple of RUN: what the kernel sees as one weight
    r, c = codes.shape; assert r % RUN == 0, r
    x = codes.reshape(r // RUN, RUN, c).astype(np.uint16); s = x.copy()
    for i in (1, 2, 3): s |= np.roll(x, i, 1) << (4 * i)
    return lut[s].reshape(r, c)
def ranks(cut):                       # rows of each part a rank takes
    return [(0, cut), (cut, N)]
names = sorted((n for n in P if n.startswith("blk.")), key=lambda n: int(n.split(".")[1]))
res = collections.Counter(); per = []
for li, name in enumerate(names):
    (o, n), _, (lo, ln), *_ = P[name]; assert n == 2 * N * K // 2 and ln == 65536
    raw = np.asarray(mm[o:o + n]).reshape(2 * N, K // 2)
    raw = raw if li == 0 else raw[:, :256]          # layer 0 in full, the others on 512 of 6656 columns
    c = np.empty((2 * N, raw.shape[1] * 2), np.uint8); c[:, 0::2] = raw & 15; c[:, 1::2] = raw >> 4
    lut = np.asarray(mm[lo:lo + ln]).view(np.int8); true = decode(c, lut)
    row = [name]
    for tag, cut in (("released", N // 2), ("whole runs", 20 * RUN)):
        bad = np.zeros((2, N), bool); stats = []
        for r, (a, b) in enumerate(ranks(cut)):
            got = decode(np.concatenate([c[a:b], c[N + a:N + b]]), lut); w = b - a
            for part in (0, 1):
                g, t = got[part * w:(part + 1) * w], true[part * N + a:part * N + b]; d = g != t
                bad[part, a:b] = d.any(1)
                if d.any(): stats.append((r, "gate up".split()[part], int(d.any(1).sum()), 100 * float(d[d.any(1)].mean()), float(np.corrcoef(g[d.any(1)].ravel(), t[d.any(1)].ravel())[0, 1])))
        row += [int((bad[0] | bad[1]).sum()), int(bad.sum())]
        if li == 0: print(tag, "cut at row", cut, "| units with a wrong gate or up row:", row[-2], "of", N, "| wrong rows:", row[-1]); [print("   rank %d %-4s %3d rows wrong, %.1f%% of their values differ, correlation with the right ones %.3f" % s) for s in stats]
    per.append(row[1:])
print(len(per), "layers; (units, rows) released:", collections.Counter((p[0], p[1]) for p in per), "whole runs:", collections.Counter((p[2], p[3]) for p in per))
