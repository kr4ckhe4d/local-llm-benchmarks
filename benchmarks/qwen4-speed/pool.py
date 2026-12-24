#!/usr/bin/env python3
"""Two setups over every set of turns they both ran: pool.py ARM ARM (files ARM*.json in run-20261224 and run-long). Writing speed, tokens a step and waits per set
and in all, and how sure the gain is: the replies of a conversation are resampled together (2,000 times), since a predictable passage lifts all of its turns."""
import json, random, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent; A, B = sys.argv[1:3]; SETS = [("NemoChonk's sessions, replies up to 400", "run-20261224", ""), ("... up to 800, six turns", "run-long", ""),
                                                                       ("Qwen4's own sessions", "run-20261224", "-own"), ("long sessions", "run-20261224", "-deep")]
def rows(arm, d, tag):
    out = []
    for rep in ("", "-2", "-3"):
        f = HERE / d / f"{arm}{tag}{rep}.json"
        if f.exists():
            j = json.loads(f.read_text()); acc = sum(v for k, v in j["counters"].items() if k.startswith("radiance:draft_accepted_total"))
            out += [{**r, "run": (tag, d, rep, r["task"]), "acc": acc, "file": str(f)} for r in j["rows"]]
    return out
def tps(rs): return sum(r["gen"] for r in rs) / sum(r["decode"] for r in rs)
def line(name, rs):
    acc = sum({r["file"]: r["acc"] for r in rs}.values()); gen = sum(r["gen"] for r in rs); w = [r["ttft"] for r in rs if r["turn"]]; c = [r["ttft"] for r in rs if not r["turn"]]
    return f"{len(rs):5} replies {gen:7} tokens {tps(rs):7.1f} tok/s {gen / (gen - acc):5.2f} a step, {1000 * sum(r['decode'] for r in rs) / (gen - acc):5.2f} ms; first token {sum(w) / len(w):.2f} s, new conversation {sum(c) / len(c):.2f} s  {name}"
al, bl = [], []
for title, d, tag in SETS:
    a, b = rows(A, d, tag), rows(B, d, tag)
    if not a or not b: continue
    print(title); print(line(A, a)); print(line(B, b)); print(f"      {100 * (tps(a) / tps(b) - 1):+.1f}%"); al += a; bl += b
print("all"); print(line(A, al)); print(line(B, bl)); random.seed(1); g = [defaultdict(list), defaultdict(list)]
for x, rs in zip(g, (al, bl)):
    for r in rs: x[r["run"]].append(r)
keys = sorted(set(g[0]) & set(g[1])); s = sorted(100 * (tps([r for k in ks for r in g[0][k]]) / tps([r for k in ks for r in g[1][k]]) - 1) for ks in ([random.choice(keys) for _ in keys] for _ in range(2000)))
print(f"writing {100 * (tps(al) / tps(bl) - 1):+.1f}% (95% of resamplings {s[50]:+.1f} to {s[1949]:+.1f}%, {len(keys)} conversations)")
