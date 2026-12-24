#!/usr/bin/env python3
"""Where card 0's time goes in a writing step, from a RADIANCE_AQL_STAMP=1 file (setups *-st): timeline.py FILE [FILE ...] [--ops[=DRAFTS]]

Every kernel of every pass has its start and end, taken while the passes run as they always do. A step is one check by the main model (the long pass, over the
drafts of the chain before it plus one token) and the drafter's rounds after it. Medians by number of drafts checked: the main pass from its first kernel's
start to its last one's end, the time inside it when no kernel ran, and the gap in front of it; then a drafter's round, and the gap in front of a round.
--ops=2 compares the files kernel by kernel over the main passes that checked two drafts."""
import csv, sys
from collections import defaultdict
from statistics import median as med

want = next((int(a.split("=")[1]) if "=" in a else 2 for a in sys.argv[1:] if a.startswith("--ops")), None); table = {}
for f in [a for a in sys.argv[1:] if not a.startswith("--")]:
    P = defaultdict(list)
    for r in csv.DictReader(open(f)):
        try: P[int(r["pass"])].append((int(r["start_ns"]), int(r["end_ns"]), r["kernel"], int(r["ordered"]), int(r["seq"]), int(r["records"])))
        except (ValueError, TypeError): pass
    passes = []
    for k in sorted(P):
        v = sorted(P[k]); busy = 0; e0 = v[0][0]
        for s, e, *_ in v: busy += max(0, e - max(s, e0)); e0 = max(e0, e)
        passes.append(dict(n=k, a=v[0][0], b=max(x[1] for x in v), busy=busy, rec=v[0][5], ks=v))
    big = max(p["rec"] for p in passes); main = [i for i, p in enumerate(passes) if p["rec"] > big * 0.8 and len(p["ks"]) > 300]
    M = defaultdict(list); rounds, rgaps, steps = [], [], defaultdict(list); per = defaultdict(lambda: [0, 0.0]); n = 0
    for h, i, j in zip(main, main[1:], main[2:]):
        t, nxt = passes[i], passes[j]; prev, dr = passes[h + 1:i], passes[i + 1:j]
        if nxt["n"] - passes[h]["n"] != j - h or not dr or not prev or (nxt["a"] - passes[h]["a"]) > 50e6: continue   # a pass missing, or between replies
        k = len(prev); M[k].append(((t["b"] - t["a"]) / 1e6, (t["b"] - t["a"] - t["busy"]) / 1e6, (t["a"] - prev[-1]["b"]) / 1e6)); steps[k, len(dr)].append((nxt["a"] - t["a"]) / 1e6)
        for a, b in zip([t, *dr], dr): rounds.append((b["b"] - b["a"]) / 1e6); rgaps.append((b["a"] - a["b"]) / 1e6)
        if k == want:
            n += 1
            for s, e, name, *_ in t["ks"]: per[name][0] += 1; per[name][1] += (e - s) / 1e3
    print(f"{f}: {len(passes)} passes; {sum(map(len, M.values()))} steps; the main pass is {big} records; a drafter's round {med(rounds):.3f} ms, the gap before one {med(rgaps):.3f}")
    print(f"{'drafts checked':>15}{'steps':>7}{'main pass ms':>14}{'idle inside':>13}{'gap before':>12}")
    for k in sorted(M):
        v = M[k]
        if len(v) >= 8: print(f"{k:15}{len(v):7}" + "".join(f"{med(x[i] for x in v):{w}.3f}" for i, w in ((0, 14), (1, 13), (2, 12))))
    if want is not None: table[f] = ({a: (c / n, us / n) for a, (c, us) in per.items()}, n)
if want is not None:
    fs = list(table); names = sorted(set().union(*(t for t, _ in table.values())), key=lambda x: -max(t.get(x, (0, 0))[1] for t, _ in table.values()))
    print(f"main passes that checked {want} drafts, us a pass (calls): " + "; ".join(f"{f.split('/')[-1]} {table[f][1]} passes, {sum(v[1] for v in table[f][0].values()):.0f} us of kernels" for f in fs))
    for x in names[:44]: print(f"   {x[:88]:88}" + "".join(f"{table[f][0].get(x, (0, 0))[1]:9.0f} ({table[f][0].get(x, (0, 0))[0]:5.1f})" for f in fs))
