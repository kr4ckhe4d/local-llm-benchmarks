#!/usr/bin/env python3
"""Where a writing step's time goes, from a profile-ops log: prof-table.py LOG [ROWS]. Subtracts an early table from the last.
ROWS = groups adds the operations up into the write-up's rows (sums = all_reduce and every ar_ operation, merged work included)."""
import collections, re, sys

tabs, cur = collections.defaultdict(list), None
for l in open(sys.argv[1], errors="replace"):
    if m := re.search(r"per-op timing, rank (\d+)", l): cur = {}; tabs[int(m[1])].append(cur); continue
    m = re.match(r"\s+(\d+)\s+([\d.]+)\s+[\d.]+\s+(host|dev)\s+(\S+)\s+([\d.]+)\s+(\S+)\s+(.*?)#(\d+)\s+(\S+)", l)
    if m and cur is not None: cur[int(m[8])] = (m[6], int(m[1]), float(m[2]), int(m[1]) * float(m[5]) / 1000, m[9])
groups = sys.argv[2:] == ["groups"]; top = 0 if groups else int(sys.argv[2]) if len(sys.argv) > 2 else 16; out = {}
for rank, t in sorted(tabs.items()):
    a, b = t[max(0, len(t) // 3)], t[-1]; g = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for i, (op, n, ms, wait, _) in b.items():
        _, n0, ms0, w0, _ = a.get(i, (op, 0, 0.0, 0.0, "")); r = g[op]; r[0] += n - n0; r[1] += ms - ms0; r[2] += wait - w0
    steps = 32 * (len(t) - 1 - max(0, len(t) // 3)); out[rank] = (g, steps)
    print(f"rank {rank}: {len(t)} tables, {steps} steps between the two used; {sum(r[1] for r in g.values()) / steps:.2f} ms a step in operations, "
          f"{sum(r[2] for r in g.values()) / steps:.2f} waiting")
names = sorted({k for g, _ in out.values() for k in g}, key=lambda k: -max(g[k][1] / s for g, s in out.values()))
print(f"{'operation':46}" + "".join(f"{f'rank {r}: calls':>15}{'ms/step':>9}{'wait':>7}" for r in out))
for k in names[:top]: print(f"{k:46}" + "".join(f"{g[k][0] / s:15.1f}{g[k][1] / s:9.3f}{g[k][2] / s:7.2f}" for g, s in out.values()))
if groups:
    kinds = {"experts": lambda k: k.startswith("moe_gemm"), "main layers, 8-bit": lambda k: k.startswith("gemm_nt_q"), "layers at 16-bit": lambda k: k == "gemm_nt",
             "sums over the cards": lambda k: k == "all_reduce" or k.startswith("ar_"), "output and draft head": lambda k: k == "logits_gemm"}
    kinds["everything else"] = lambda k, first=tuple(kinds.values()): not any(f(k) for f in first)
    kinds["all operations"] = lambda k: True
    for name, f in kinds.items(): print(f"{name:24}" + " / ".join(f"{sum(v[1] for k, v in g.items() if f(k)) / s:.2f}" for g, s in out.values()))
