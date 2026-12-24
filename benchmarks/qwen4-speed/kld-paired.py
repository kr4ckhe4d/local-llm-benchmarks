#!/usr/bin/env python3
"""Is one setup further from BF16 than another? kld-paired.py REF.json A.json B.json: both scored on the same positions (../chat-kld.py), so the
difference is taken position by position; the error comes from the positions and, more carefully, from the 32 prompts."""
import json, math, sys
R, A, B = (json.load(open(f)) for f in sys.argv[1:4]); by = {i["prompt"]: i for i in R["items"]}; b = {i["prompt"]: i for i in B["items"]}; d, same, per = [], [], []


def kl(r, t): f = min(t.values()); return max(sum(math.exp(l) * (l - t.get(k, f)) for k, l in r.items()), 0.0)


for x in A["items"]:
    mine = []
    for r, p, q in zip(by[x["prompt"]]["top"], x["top"], b[x["prompt"]]["top"]):
        if r is None or p is None or q is None: continue
        t = max(r, key=r.get); mine.append(kl(r, p) - kl(r, q)); same.append((t == max(p, key=p.get)) - (t == max(q, key=q.get)))
    d += mine; per.append((sum(mine), len(mine)))
n = len(d); m = sum(d) / n; se = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1) / n); k = len(per); se2 = math.sqrt(sum((s - m * c) ** 2 for s, c in per) * k / (k - 1)) / n
print(f"{A['label']} minus {B['label']}: KLD {m:+.4f} +/- {se:.4f} by position, +/- {se2:.4f} by prompt; same top token {100 * sum(same) / n:+.2f} points; {n} positions")
