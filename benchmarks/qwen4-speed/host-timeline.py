#!/usr/bin/env python3
"""What the engine's threads do while card 0 runs a writing step: host-timeline.py NAME DIR [--steps=N] [--from=K]

NAME.stamps (RADIANCE_AQL_STAMP) has the start and end of each kernel, NAME.host (hosttrace.c) when a thread rang a queue's doorbell (hands work over), waited
on a signal or slept. Both use the clock that runs since boot. Prints N steps in the middle of the run: the passes on the card, then the threads' events in
microseconds from the end of the main pass."""
import csv, struct, sys
from collections import defaultdict

args = [a for a in sys.argv[1:] if not a.startswith("--")]; opt = dict(a.lstrip("-").split("=") for a in sys.argv[1:] if a.startswith("--"))
name, d = args; P = defaultdict(list)
for r in csv.DictReader(open(f"{d}/{name}.stamps")):
    try: P[int(r["pass"])].append((int(r["start_ns"]), int(r["end_ns"]), int(r["records"])))
    except (ValueError, TypeError): pass
ks = sorted(P); big = max(v[0][2] for v in P.values())
info = {k: (min(x[0] for x in P[k]), max(x[1] for x in P[k]), P[k][0][2] > big * 0.8 and len(P[k]) > 300) for k in ks}
raw = open(f"{d}/{name}.host", "rb").read(); n = min(struct.unpack_from("<Q", raw)[0], (len(raw) - 64) // 40)
ev = sorted(struct.unpack_from("<QQQQII", raw, 64 + 40 * i) for i in range(n)); print(f"{len(ks)} passes, {n} host events")
mains = [k for k in ks if info[k][2]]; first = int(opt.get("from", len(mains) // 2)); KIND = {1: "ring", 2: "store", 3: "WAIT", 13: "spin", 4: "sleep"}
for a, b in list(zip(mains, mains[1:]))[first:first + int(opt.get("steps", 3))]:
    s, e, _ = info[a]; end = info[b][0]; rel = lambda t: (t - e) / 1e3  # noqa: E731
    print(f"\nmain pass {a}: {rel(s):.0f} .. 0 | rounds " + " ".join(f"{rel(info[k][0]):.0f}..{rel(info[k][1]):.0f}" for k in ks if a < k < b) + f" | next main {rel(end):.0f}")
    line = None
    for t0, t1, x, y, tid, kind in ev:
        if t1 < s - 1.6e6 or t0 > end: continue
        what = f"{KIND.get(kind, kind)}"
        key = (tid, what)
        if line and line[0] == key and rel(t0) - line[2] < 15: line[2] = rel(t1); line[3] += 1; continue
        if line: print(f"   {line[1]:8.0f} .. {line[2]:6.0f}  thread {line[0][0]:4}  {line[0][1]} x{line[3]}")
        line = [key, rel(t0), rel(t1), 1]
    if line: print(f"   {line[1]:8.0f} .. {line[2]:6.0f}  thread {line[0][0]:4}  {line[0][1]} x{line[3]}")
