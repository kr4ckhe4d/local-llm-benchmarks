#!/usr/bin/env python3
"""What any rule for stopping the drafter would give, worked out from one logged run: depth-sim.py LOG [BASE_MS DRAFT_MS | SERVER.log]

The log (RADIANCE_DEBUG_CONC_LOG, setup log8) comes from a server that drafts eight tokens on every step and checks each on its own, so for every step
we know how sure the drafter was of each draft (its largest probability, s1..s8) and how many were accepted. A rule that would have stopped at d drafts
gets min(accepted, d) + 1 tokens and pays BASE_MS + d x DRAFT_MS (6.0 and 0.95 unless given: the step times Radiance logs by depth, 7.9 ms at two drafts
to 11.7 at six), or the measured times by number of drafts in the last such line of SERVER.log (a line is fitted where a depth is missing). Rules: Radiance's own (go on while the product of the s's is at least STOP, decided one draft behind or not), and its cost rule (go on
while the draft's chance of being accepted, read from the same log, pays for its time).
"""
import re
import sys
from collections import defaultdict

if len(sys.argv) == 3:
    line = [l for l in open(sys.argv[2], errors="replace") if "by drafts made" in l][-1]
    seen = {int(k): float(us) / 1000 for k, us, n in re.findall(r"(\d+): (\d+) us \((\d+)\)", line) if int(n) >= 20}
    mx, my = sum(seen) / len(seen), sum(seen.values()) / len(seen); STEP = sum((k - mx) * (v - my) for k, v in seen.items()) / sum((k - mx) ** 2 for k in seen); BASE = my - STEP * mx
else:
    BASE, STEP = (float(x) for x in (sys.argv[2:4] or (6.0, 0.95))); seen = {}
MS = lambda d: seen.get(d, BASE + d * STEP)  # noqa: E731
steps, chain, last = [], {}, {}
for l in open(sys.argv[1]):
    if not l.startswith("S ") or l.count("|") != 2 or not l.endswith("\n"): continue  # a run still going leaves half a line
    head, ent, ch = (x.strip() for x in l[2:].split("|")); ns = int(head.split()[1])
    for e in filter(None, ent.split(";")):
        seq, pre, _, spec, acc, ctx = map(int, e.split(","))
        if not pre and spec > 0 and acc >= 0 and seq in chain:
            s = chain.pop(seq)
            if len(s) >= spec: steps.append((s[:spec], acc, ctx, (ns - last[seq]) / 1e6 if seq in last else None))
        last[seq] = ns
    for c in filter(None, ch.split(";")):
        f = c.split(","); chain[int(f[0])] = [float(x) for x in f[5:]] if f[4] == "0" else []
deep = max(len(s) for s, *_ in steps); steps = [x for x in steps if len(x[0]) == deep]; n = len(steps)
t = sorted(x[3] for x in steps if x[3] and x[3] < 40)
print(f"{n} steps of {deep} drafts, {1 + sum(a for _, a, *_ in steps) / n:.2f} tokens a step, median {t[len(t) // 2]:.2f} ms a step; model {BASE + deep * STEP:.2f} ms")
print("accepted at each depth, given all before it were:", " ".join(f"{100 * sum(a > j for _, a, *_ in steps) / max(1, sum(a >= j for _, a, *_ in steps)):.0f}%" for j in range(deep)))


def score(depth):
    tok = ms = dr = 0
    for s, a, *_ in steps:
        d = depth(s); tok += 1 + min(a, d); ms += MS(d); dr += d
    return 1000 * tok / ms, tok / n, dr / n


def stop(th, lag, hi, lo=1):
    def f(s):
        d, c = 1, 1.0
        for j in range(2, hi + 1):
            need = j - 1 - lag
            if need >= 1: c *= s[need - 1]
            if j > lo and c < th: break
            d = j
        return d
    return f


# the chance that draft j is accepted (with all before it), by the product of the s's read one draft behind (lag 1) or up to the draft before (lag 0)
def table(lag, own=False, bins=12):
    cnt = defaultdict(lambda: [0, 0])
    for s, a, *_ in steps:
        c = 1.0
        for j in range(1, deep + 1):
            need = j if own else j - 1 - lag
            c = 1.0
            for x in s[:max(0, need)]: c *= x
            k = cnt[j, min(bins - 1, int(c * bins))]; k[0] += 1; k[1] += a >= j
    return lambda j, c: (lambda k: k[1] / k[0] if k[0] else 0.0)(cnt[j, min(bins - 1, int(c * bins))])


def cost(lag, hi, lam, own=False):
    p = table(lag, own)
    def f(s):
        d = 0
        for j in range(1, hi + 1):
            c = 1.0
            for x in s[:max(0, j if own else j - 1 - lag)]: c *= x
            if j > 1 and p(j, c) < lam * STEP: break
            d = j
        return d
    return f


rows = []
for hi in (6, 7, 8, 10, 12, 15):
    if hi > deep: continue
    for lag in (1, 0):
        for th in (0.95, 0.9, 0.85, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1): rows.append((f"stop {th:.2f}, up to {hi}, lag {lag}", *score(stop(th, lag, hi))))
        best = max(r[1] for r in rows) / 1000
        for m in (0.8, 1.0, 1.2): rows.append((f"cost rule x{m}, up to {hi}, lag {lag}", *score(cost(lag, hi, best * m))))
for hi in range(1, deep + 1): rows.append((f"always {hi}", *score(lambda s, hi=hi: hi)))
rows.append((f"knowing the answer (up to {deep})", *(lambda tok, ms, d: (1000 * tok / ms, tok / n, d / n))(sum(1 + a for _, a, *_ in steps), sum(MS(max(1, a)) for _, a, *_ in steps), sum(max(1, a) for _, a, *_ in steps))))
now = next(r for r in rows if r[0] == "stop 0.85, up to 6, lag 1")
print(f"{'rule':38}{'tok/s':>8}{'vs now':>8}{'tok/step':>10}{'drafted':>9}")
for r in rows: print(f"{r[0]:38}{r[1]:8.1f}{100 * r[1] / now[1] - 100:+7.1f}%{r[2]:10.2f}{r[3]:9.2f}")
