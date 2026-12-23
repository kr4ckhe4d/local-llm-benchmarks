#!/usr/bin/env python3
"""Is one label's time per run really different from another's? compare-time.py LABEL LABEL (folders in results/, same tasks).
Ratio of wall times within each task (geometric mean), and a permutation test that swaps runs between the two inside a task."""
import collections, json, math, random, sys
from pathlib import Path

def load(label):
    d = collections.defaultdict(list)
    for x in open(Path(__file__).parent / "results" / label / "results.jsonl"): r = json.loads(x); d[r["task"]].append(r["wall_s"])
    return d

a, b = load(sys.argv[1]), load(sys.argv[2]); tasks = sorted(set(a) & set(b)); N = 20000; random.seed(1)
logs = [([math.log(s) for s in a[t]], [math.log(s) for s in b[t]]) for t in tasks]
gap = lambda z, k: sum(z[:k]) / k - sum(z[k:]) / (len(z) - k)
seen, hits = sum(gap(x + y, len(x)) for x, y in logs) / len(logs), 0
for _ in range(N):
    s = 0
    for x, y in logs: z = x + y; random.shuffle(z); s += gap(z, len(x))
    hits += abs(s / len(logs)) >= abs(seen) - 1e-12
mean = lambda d: sum(map(sum, d.values())) / sum(map(len, d.values())) / 60
print(f"{sys.argv[1]} {mean(a):.2f} min a run, {sys.argv[2]} {mean(b):.2f}; within a task {math.exp(seen):.2f} times as long, p = {(hits + 1) / (N + 1):.2g} ({len(tasks)} tasks)")
