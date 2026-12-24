#!/usr/bin/env python3
"""The saved coding turns of several setups side by side, and how sure the last one's gain over the first is: table.py RUN/ARM [RUN/ARM ...]

Reads RUN/ARM/replay-*.json (measure.sh; ../mistral5-nano/radiance/replay-bench.py). For the gain the replies of a conversation are drawn again together, 2,000 times
(as ../qwen4-speed/pool.py does), since a passage that is easy to guess lifts all of its turns."""
import json, random, re, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent; SETS = {"nemo": "NemoChonk's sessions, six replies of up to 800 tokens each", "own": "Qwen4's own sessions", "deep": "long sessions (26K to 103K tokens)"}


def rows(arm):
    out = []
    for f in sorted((HERE / arm).glob("replay-*.json")):
        s, rep = re.search(r"-(nemo|own|deep)-(\d)[.]json$", f.name).groups(); j = json.loads(f.read_text())
        acc = sum(v for k, v in j["counters"].items() if k.startswith("radiance:draft_accepted_total")); out += [{**r, "set": s, "run": (s, rep, r["task"]), "acc": acc, "file": f.name} for r in j["rows"]]
    return out


def tps(rs): return sum(r["gen"] for r in rs) / sum(r["decode"] for r in rs)


def line(name, rs):
    acc = sum({r["file"]: r["acc"] for r in rs}.values()); gen = sum(r["gen"] for r in rs); dec = sum(r["decode"] for r in rs); warm, cold = ([r["ttft"] for r in rs if bool(r["turn"]) == t] for t in (True, False))
    return (f"  {name:34} {tps(rs):6.1f} tok/s, {gen / (gen - acc):.2f} tokens a step of {1000 * dec / (gen - acc):5.2f} ms; follow-up {sum(warm) / len(warm):.2f} s (median {sorted(warm)[len(warm) // 2]:.2f}, "
            f"{sum(w > 1 for w in warm)} of {len(warm)} over 1 s), whole reply {sum(r['ttft'] + r['decode'] for r in rs if r['turn']) / len(warm):.2f} s; new conversation {sum(cold) / len(cold):.2f} s; {len(rs)} replies, {gen} tokens")


arms = {a: rows(a) for a in sys.argv[1:]}
for s, title in SETS.items():
    if any(r["set"] == s for rs in arms.values() for r in rs): print(title); [print(line(a, x)) for a, rs in arms.items() if (x := [r for r in rs if r["set"] == s])]
print("all"); [print(line(a, rs)) for a, rs in arms.items()]
a, b = list(arms.values())[0], list(arms.values())[-1]; g = [defaultdict(list), defaultdict(list)]; random.seed(1)
for x, rs in zip(g, (a, b)): [x[r["run"]].append(r) for r in rs]
keys = sorted(set(g[0]) & set(g[1])); pick = lambda x, ks: [r for k in ks for r in x[k]]  # noqa: E731
s = sorted(100 * (tps(pick(g[1], ks)) / tps(pick(g[0], ks)) - 1) for ks in ([random.choice(keys) for _ in keys] for _ in range(2000)))
print(f"last against first, the {len(keys)} conversations both have: writing {100 * (tps(pick(g[1], keys)) / tps(pick(g[0], keys)) - 1):+.0f}% (95% of resamplings {s[50]:+.0f} to {s[1949]:+.0f}%)")
