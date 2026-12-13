#!/usr/bin/env python3
"""Summary of the MI325X battery (runs-mi325x/runs): per arm and set, and paired McNemar tests pooled over seeds."""
import json, math, os, sys

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs-mi325x/runs")
ARMS = ["k8", "k16eq4", "k16"]
SEEDS = [1, 2]
SETS = [("aime25", "AIME 2025 (30)"), ("hmmt25", "HMMT Feb 2025 (30)"), ("math5", "MATH-500 L5 (134)"), ("", "all (194)")]


def load(arm, seed):
    return {r["id"]: r for r in map(json.loads, open(f"{D}/{arm}-high-s{seed}.jsonl"))}


R = {(a, s): load(a, s) for a in ARMS for s in SEEDS}


def mcnemar(b, c):
    n = b + c
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n) if n else 1.0


print("| arm | set | seed 1 | seed 2 | both | tokens (both) | truncated |")
print("|---|---|---:|---:|---:|---:|---:|")
for a in ARMS:
    for pre, label in SETS:
        cs, tok, tr, n = [], 0, 0, 0
        for s in SEEDS:
            rows = [r for k, r in R[(a, s)].items() if k.startswith(pre)]
            cs.append(sum(r["correct"] for r in rows)); n = len(rows)
            tok += sum(r["completion_tokens"] for r in rows); tr += sum(r["finish"] == "length" for r in rows)
        print(f"| {a} | {label} | {cs[0]}/{n} | {cs[1]}/{n} | {100*sum(cs)/(2*n):.1f}% | {tok:,} | {tr} |")

print("\npaired, both seeds pooled (item x seed):")
for x, y in [("k8", "k16eq4"), ("k8", "k16"), ("k16", "k16eq4")]:
    b = c = tx = ty = 0
    for s in SEEDS:
        for i, r in R[(x, s)].items():
            q = R[(y, s)][i]
            b += r["correct"] and not q["correct"]; c += q["correct"] and not r["correct"]
            tx += r["completion_tokens"]; ty += q["completion_tokens"]
    print(f"  {x} vs {y}: {x} only {b}, {y} only {c}, diff {100*(c-b)/388:+.1f} pp, McNemar p = {mcnemar(b, c):.3f}; tokens {100*(ty-tx)/tx:+.1f}%")

print("\nseed noise (same arm, seed 1 vs seed 2):")
for a in ARMS:
    b = sum(R[(a, 1)][i]["correct"] and not R[(a, 2)][i]["correct"] for i in R[(a, 1)])
    c = sum(R[(a, 2)][i]["correct"] and not R[(a, 1)][i]["correct"] for i in R[(a, 1)])
    print(f"  {a}: s1 only {b}, s2 only {c}, diff {100*(c-b)/194:+.1f} pp, McNemar p = {mcnemar(b, c):.3f}")
