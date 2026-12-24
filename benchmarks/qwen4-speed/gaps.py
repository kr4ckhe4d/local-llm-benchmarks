#!/usr/bin/env python3
"""Where in the main pass card 0 stands idle: gaps.py FILE [DRAFTS]. For the main passes that checked DRAFTS drafts (2): the places (record number) with
the most idle time in front of them, the kernel before and after, and how long the wait is (median and nine in ten)."""
import csv, sys
from collections import defaultdict
from statistics import median as med
f = sys.argv[1]; P = defaultdict(list)
for r in csv.DictReader(open(f)):
    try: P[int(r["pass"])].append((int(r["start_ns"]), int(r["end_ns"]), r["kernel"], int(r["seq"]), int(r["play"]), int(r["records"]), int(r["queue"])))
    except (ValueError, TypeError): pass
big = max(v[0][5] for v in P.values()); G = defaultdict(list); n = 0; tot = []
short = lambda k: k.replace("_ZN12_GLOBAL__N_1", "").lstrip("0123456789")[:46]  # noqa: E731
for k, v in P.items():
    if v[0][5] < big * 0.8 or len(v) < 300: continue
    v.sort(); n += 1; e0, last = v[0][1], v[0]; t = 0
    for x in v[1:]:
        if x[0] > e0: G[x[3]].append(((x[0] - e0) / 1e3, short(last[2]), short(x[2]), x[4], last[3])); t += x[0] - e0
        if x[1] > e0: e0, last = x[1], x
    tot.append(t / 1e3)
print(f"{f}: {n} main passes, idle {med(tot):.0f} us a pass")
for s, v in sorted(G.items(), key=lambda x: -sum(g[0] for g in x[1]))[:14]:
    q = sorted(g[0] for g in v); c = max(set((g[1], g[2], g[3]) for g in v), key=[(g[1], g[2], g[3]) for g in v].count)
    print(f"  record {s:4} (stretch {c[2]:3}): idle before it in {100 * len(v) / n:3.0f}% of passes, median {med(q):6.1f} us, 90% under {q[int(len(q) * 0.9)]:6.1f}; {sum(q) / n:6.1f} us a pass | {c[0]} -> {c[1]}")
