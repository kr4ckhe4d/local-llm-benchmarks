#!/usr/bin/env python3
"""What each kernel adds to a pass on card 0: critical.py FILE [FILE ...] [--draft] [--drafts=N] [--top=N]

Chained kernels start early and wait on the card for the ones before them, so their own run times overlap and add up to three times the pass. Here a kernel is
charged with how far it moves the pass's finish line: its end minus the latest end of everything before it (waits and launch gaps included). The charges add up
to the pass. Main passes that checked N drafts (2), or with --draft the drafter's rounds. 'n' is launches a pass, 'gap' the part of the charge when no kernel ran."""
import csv, re, sys
from collections import defaultdict
from statistics import mean

args = sys.argv[1:]; opt = {a.split("=")[0]: (a.split("=") + ["1"])[1] for a in args if a.startswith("--")}; files = [a for a in args if not a.startswith("--")]
draft, want, top = "--draft" in opt, int(opt.get("--drafts", 2)), int(opt.get("--top", 34)); out = {}
def short(k):
    k = re.sub(r"^_ZN12_GLOBAL__N_1\d{2,3}", "", k); k = re.sub(r"^_Z\d+", "", k); return re.sub(r"(EvP|EEvP|Ev|EEEv).*", "", k)[:60]
for f in files:
    P = defaultdict(list)
    for r in csv.DictReader(open(f)):
        try: P[int(r["pass"])].append((int(r["seq"]), int(r["start_ns"]), int(r["end_ns"]), r["kernel"], int(r["records"]), int(r["play"])))
        except (ValueError, TypeError): pass
    ks = sorted(P); big = max(v[0][4] for v in P.values()); ismain = {k: P[k][0][4] > big * 0.8 and len(P[k]) > 300 for k in ks}; T = defaultdict(lambda: [0, 0.0, 0.0]); n = 0; tot = []; before = 0
    for i, k in enumerate(ks):
        if ismain[k]: d, before = before, 0
        else: d = None; before += 1
        if (draft and ismain[k]) or (not draft and d != want): continue
        v = sorted(P[k], key=lambda x: (x[5], x[0])); front = v[0][1]; n += 1; s0 = front
        for seq, a, b, name, *_ in v:
            t = T[short(name)]; t[0] += 1
            if b > front: t[1] += b - front; t[2] += max(0, a - front); front = b
        tot.append(front - s0)
    out[f] = ({k: (c / n, u / n / 1e3, g / n / 1e3) for k, (c, u, g) in T.items()}, n, mean(tot) / 1e3)
print("; ".join(f"{f.split('/')[-1]}: {out[f][1]} passes, {out[f][2]:.0f} us each" for f in files))
print(f"{'us a pass (n, gap)':60}" + "".join(f"{f.split('/')[-1]:>24}" for f in files))
for k in sorted(set().union(*(o[0] for o in out.values())), key=lambda k: -max(o[0].get(k, (0, 0, 0))[1] for o in out.values()))[:top]:
    print(f"{k:60}" + "".join("{1:12.0f} ({0:4.0f},{2:4.0f})".format(*out[f][0].get(k, (0, 0, 0))) for f in files))
