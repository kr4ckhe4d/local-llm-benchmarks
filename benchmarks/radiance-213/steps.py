#!/usr/bin/env python3
"""steps.py LOG: what a checked guess costs at each length, and which fixed price would write fastest, from the step lines RADIANCE_DEBUG_CONC_LOG writes into a server's log (gem-log).

Each decode step's time is fitted as base + a a checked token + b a round of the drafter, by length. Then every step is played again under other rules: a round is made while its chance of being
accepted (Radiance's built-in table, read from the drafter's own confidence) is above lam x (row + round), and a made guess is checked while it is above lam x row. The log's own rule drafts
generously, so a stricter one is a cut of what happened; a rule that wants more guesses than were made is cut short here, so it looks a little worse than it is."""
import re, sys
from collections import defaultdict

import numpy as np

X = [0, .3, .5, .7, .85, .95, .99, 1]   # core/sched/draft_depth.h, draft_depth_load_defaults: acceptance of draft 2, 3, 4, 5 and later by confidence; read one round behind (T0) and with the draft's own (T2)
T0 = [[.575] * 8, [.239, .239, .239, .279, .337, .420, .546, .809], [.094, .119, .172, .288, .396, .526, .669, .855], [.055, .088, .186, .322, .457, .579, .710, .847]]
T1 = [[.318, .318, .341, .403, .462, .575, .723, .890], [.138, .185, .273, .380, .503, .660, .790, .931], [.092, .137, .241, .411, .555, .711, .810, .909], [.056, .112, .276, .414, .540, .651, .823, .916]]
T2 = [[.251, .305, .416, .532, .649, .809, .919, .981], [.147, .220, .367, .519, .661, .824, .909, .971], [.096, .166, .346, .508, .648, .783, .914, .970], [.063, .142, .352, .478, .594, .769, .899, .968]]
cal = lambda T, j, c: 1.0 if j < 2 else float(np.interp(c, X, T[min(j, 5) - 2]))
BINS = [(0, 20000, "under 20K"), (20000, 50000, "20-50K"), (50000, 90000, "50-90K"), (90000, 150000, "90-150K"), (150000, 200000, "150-200K"), (200000, 300000, "over 200K")]


def rows(path):
    """(step, ns, verify rows, rounds, context, accepted, drafts verified, [confidences of this step's own chain]) of the steps that decode one sequence and nothing else"""
    for l in open(path, errors="replace"):
        m = re.match(r"S (\d+) (\d+) \d+ \d+ (\d+) (\d+) (\d+) \d+ \| ([^|]*) \| (.*)", l)
        if not m: continue
        e = [x.split(",") for x in m[6].split(";") if x]; d = m[7].strip().split(";")[0].split(",") if m[7].strip() else []
        ok = len(e) == 1 and e[0][1] == "0"
        try: yield int(m[1]), int(m[2]), int(m[3]), int(m[4]), int(e[0][5]) if e else 0, int(e[0][4]) if e else -1, int(e[0][3]) if e else 0, [float(v) for v in d[5:]], (int(d[1]) if d else 0), ok
        except (ValueError, IndexError): continue     # another log line cut into this one


R = list(rows(sys.argv[1])); by = defaultdict(list)
for a, b, c in zip(R, R[1:], R[2:]):
    # step b: its time runs from a's end; its own chain (made in b) is verified in c
    if a[9] and b[9] and c[9] and b[0] == a[0] + 1 and c[0] == b[0] + 1: by[next(i for i, x in enumerate(BINS) if x[0] <= b[4] < x[1])].append(((b[1] - a[1]) / 1e6, b[2], b[3], c[5], c[6], b[7]))
fit = {}
for i, (_, _, name) in enumerate(BINS):
    S = by.get(i)
    if not S or len(S) < 150: continue
    ms = np.array([s[0] for s in S]); med = np.median(ms); S = [s for s in S if .4 * med < s[0] < 2.5 * med]; A = np.array([[1, s[1], s[2]] for s in S], float); y = np.array([s[0] for s in S])
    th, *_ = np.linalg.lstsq(A, y, rcond=None); keep = np.abs(y - A @ th) < 4 * np.std(y - A @ th); th, *_ = np.linalg.lstsq(A[keep], y[keep], rcond=None)
    err = np.std(y[keep] - A[keep] @ th) * np.sqrt(np.diag(np.linalg.inv(A[keep].T @ A[keep]))); fit[i] = (th, S)
    tok = sum(1 + max(0, s[3]) for s in S); print(f"{name:10s} {len(S):5d} steps  {tok / y.sum() * 1000:6.1f} tok/s  {y.mean():5.1f} ms, {tok / len(S):.2f} tokens, {A[:, 1].mean() - 1:.2f} checked, {A[:, 2].mean():.2f} made a step"
        f" | step = {th[0]:.1f} + {th[1]:.2f} (+-{err[1]:.2f}) a checked token + {th[2]:.2f} (+-{err[2]:.2f}) a round")


def play(S, th, lr, lb, always=2):
    """tokens and milliseconds under the rule: lr = lam x row, lb = lam x (row + round)"""
    tok = t = 0.0
    for ms, r, d, acc, ver, s in S:
        if not s: tok += 1 + max(0, acc); t += th[0] + th[1] * r + th[2] * d; continue     # copied text: no drafter round to decide
        conf = [1.0]
        for v in s: conf.append(conf[-1] * v)
        n = min(always, len(s))
        while n < len(s) and cal(T0, n + 1, conf[n - 1]) >= lb: n += 1          # round n + 1, decided with rounds 1 .. n - 1 read
        k = 1
        while k < n and k < ver and cal(T2 if k + 1 <= n - 1 else T1, k + 1, conf[min(k + 1, n - 1)]) >= lr: k += 1
        tok += 1 + min(max(0, acc), k); t += th[0] + th[1] * (1 + k) + th[2] * n
    return tok, t


if fit:
    print("\ntok/s by rule (a round while its chance is above X, a guess checked while above Y), and as it ran:")
    print(f"{'':18s}" + "".join(f"{BINS[i][2]:>12s}" for i in fit)); print(f"{'as it ran':18s}" + "".join(f"{sum(1 + max(0, s[3]) for s in S) / sum(th[0] + th[1] * s[1] + th[2] * s[2] for s in S) * 1000:12.1f}" for th, S in fit.values()))
    for lb in (.10, .15, .20, .25, .30, .35, .40, .45, .50):
        for q in (.5, .75, 1.0): print(f"{lb:8.2f} {lb * q:8.2f} " + "".join(f"{(lambda a: a[0] / a[1] * 1000)(play(S, th, lb * q, lb)):12.1f}" for th, S in fit.values()))
