#!/usr/bin/env python3
"""depth-sim.py with the two prices of a draft apart, for rules that make a draft and then do not check it: late-sim.py LOG [BASE ROUND ROW]
A round of the drafter costs ROUND ms, a draft the main model checks ROW ms (6.0, 0.41 and 0.54 unless given). Radiance's load-aware rule (--draft-depth-load
on, --draft-depth-load-from 1) makes drafts by a chance read one round behind and, when it sends the check, drops the last ones again if the drafter's later
probabilities say they will fail (the 'late choice': every probability but the last round's is known by then)."""
import sys
from collections import defaultdict
sys.argv = [a for a in sys.argv]
BASE, ROUND, ROW = (float(x) for x in (sys.argv[2:5] or (6.0, 0.41, 0.54)))
steps, chain = [], {}
for l in open(sys.argv[1]):
    if not l.startswith("S ") or l.count("|") != 2 or not l.endswith("\n"): continue
    head, ent, ch = (x.strip() for x in l[2:].split("|"))
    for e in filter(None, ent.split(";")):
        seq, pre, _, spec, acc, ctx = map(int, e.split(","))
        if not pre and spec > 0 and acc >= 0 and seq in chain:
            s = chain.pop(seq)
            if len(s) >= spec: steps.append((s[:spec], acc))
    for c in filter(None, ch.split(";")):
        f = c.split(","); chain[int(f[0])] = [float(x) for x in f[5:]] if f[4] == "0" else []
deep = max(len(s) for s, _ in steps); steps = [x for x in steps if len(x[0]) == deep]; n = len(steps)
half = [steps[::2], steps[1::2]]                       # chances are read from one half and tried on the other
B = 16


def conf(s, m):
    c = 1.0
    for x in s[:max(0, m)]: c *= x
    return c


def tables(part):
    """chance that drafts 1..j are all accepted, given they were made, by the product of the first m probabilities (m = j-2 .. j)"""
    c = defaultdict(lambda: [0.5, 1.0])
    for s, a in part:
        for j in range(1, deep + 1):
            for m in (j - 2, j - 1, j):
                k = c[j, m - j, min(B - 1, int(conf(s, m) * B))]; k[0] += a >= j; k[1] += 1
    return {k: v[0] / v[1] for k, v in c.items()}


def run(rule):
    tok = ms = made = kept = 0
    for i in (0, 1):
        t = tables(half[i]); P = lambda s, j, m: t.get((j, m - j, min(B - 1, int(conf(s, m) * B))), 0.0)
        for s, a in half[1 - i]:
            d, k = rule(s, P); tok += 1 + min(a, k); ms += BASE + d * ROUND + k * ROW; made += d; kept += k
    return 1000 * tok / ms, tok / n, made / n, kept / n


def stop(th, hi, lag=1):
    def f(s, P):
        d = 1
        while d < hi and conf(s, d - lag) >= th: d += 1
        return d, d
    return f


def late(pround, prow, hi, lag=1, llag=1):
    def f(s, P):
        d = 1
        while d < hi and P(s, d + 1, d - lag) >= pround: d += 1
        k = 1
        while k < d and P(s, k + 1, min(k + 1, d - llag) if min(k + 1, d - llag) >= k - 1 else k - 1) >= prow: k += 1
        return d, k
    return f


base = run(stop(0.85, 6)); print(f"{n} steps; now (stop 0.85, up to 6): {base[0]:.1f} tok/s, {base[1]:.2f} tokens a step, {base[2]:.2f} drafts")
for hi in (6, 8, 10, 12):
    if hi > deep: continue
    for name, lag, llag in (("one behind, late choice one behind", 1, 1), ("one behind, late choice with all", 1, 0), ("up to date, no late choice", 0, None), ("one behind, no late choice", 1, None)):
        best = max(((run(late(a, b if llag is not None else -1, hi, lag, llag or 0)), a, b) for a in (0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5) for b in ((0.1, 0.15, 0.2, 0.25, 0.3, 0.4) if llag is not None else (0,))), key=lambda x: x[0][0])
        r, a, b = best; print(f"up to {hi:2}, {name:36}: {r[0]:.1f} tok/s ({100 * r[0] / base[0] - 100:+.1f}%), {r[1]:.2f} tokens a step, {r[2]:.2f} made, {r[3]:.2f} checked (make at {a}, check at {b})")
