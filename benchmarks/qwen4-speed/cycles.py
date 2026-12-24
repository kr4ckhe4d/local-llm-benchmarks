#!/usr/bin/env python3
"""Step times by the number of drafts, from the servers' own logs, and what each setup would write if every one drafted and accepted alike: cycles.py DIR ARM...

Radiance logs, every 4,096 steps, how long the card's cycle was after steps of 1, 2, 3 ... drafts. The text of two setups differs, so their tok/s differ by
luck (about 8% a pass); the step times do not depend on the text. 'even mix' weighs every setup's step times by the same shares of depths (all setups pooled)."""
import re, sys
from pathlib import Path
d = Path(sys.argv[1]); arms = sys.argv[2:]; got = {}
for a in arms:
    f = d / f"{a}.log"
    if not f.exists(): continue
    l = [x for x in f.read_text(errors="replace").splitlines() if "by drafts made" in x]
    if l: got[a] = {int(k): (float(us) / 1000, int(n)) for k, us, n in re.findall(r"(\d+): (\d+) us \((\d+)\)", l[-1]) if int(n) >= 20}
ks = sorted(set.intersection(*(set(v) for v in got.values()))); tot = {k: sum(v[k][1] for v in got.values()) for k in ks}; S = sum(tot.values())
print(f"{'setup':14}" + "".join(f"{k:>8}" for k in ks) + "  even mix  vs first"); base = None
for a, v in got.items():
    m = sum(v[k][0] * tot[k] for k in ks) / S; base = base or m
    print(f"{a:14}" + "".join(f"{v[k][0]:8.2f}" for k in ks) + f"{m:10.2f}{100 * (base / m - 1):+9.1f}%")
