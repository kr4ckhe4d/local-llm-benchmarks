#!/usr/bin/env python3
"""lengths.py: writing speed by length of the conversation (very-deep.py's six sampled replies at each length), the setup of 2026-12-12 beside the one of 2026-12-25.
Prints the tables and writes run-price/lengths-ARM.json in engine-bench.py's shape for the site's charts."""
import json, math
from pathlib import Path

D = Path(__file__).resolve().parent; T5 = 2.571   # 95% point of Student's t, 5 degrees of freedom
MODELS = {"gem": ("gem-now", "gem-t30", [8000, 60000, 120000, 180000, 237000]), "ink": ("ink-now", "ink-w7", [237000])}


def rows(arm, n):
    router = {"ink-w7": "inkling-2-mini-radiance-u6e-256k"}.get(arm, "-")
    for f in (f"run-best/{arm}/deep-{n}-{arm}.json", f"run-price/{arm}/deep-{n}-{arm}.json", f"run-more/{arm}/very-deep-{arm}.json", f"router-20261225/{router}/very-deep.json"):
        if (D / f).exists() and (n == 237000 or "very-deep" not in f): return json.loads((D / f).read_text())["rows"]
    raise SystemExit(f"nothing for {arm} at {n}")


speed = lambda R: sum(x["gen"] - 1 for x in R) / sum(x["decode"] for x in R)  # noqa: E731
for m, (old, new, sizes) in MODELS.items():
    out = {old: [], new: []}; print(f"{m}: tokens before the reply, {old}, {new}, change reply by reply (95% interval)")
    for n in sizes:
        a, b = rows(old, n), rows(new, n); r = [math.log((y["gen"] - 1) / y["decode"] * x["decode"] / (x["gen"] - 1)) for x, y in zip(a, b)]
        mean = sum(r) / len(r); h = T5 * math.sqrt(sum((v - mean) ** 2 for v in r) / 5 / 6); p = [f"{100 * (math.exp(v) - 1):+.0f}" for v in (mean, mean - h, mean + h)]
        print(f"  {round(sum(x['prompt'] for x in b) / 6):7d} {speed(a):7.1f} {speed(b):7.1f}   {p[0]}% ({p[1]} to {p[2]})   follow-up's first token {sum(x['ttft'] for x in a[1:]) / 5:.2f} -> {sum(x['ttft'] for x in b[1:]) / 5:.2f} s")
        for arm, R in ((old, a), (new, b)): out[arm].append({"prompt_tokens": round(sum(x["prompt"] for x in R) / 6), "decode_tps": speed(R)})
    for arm, d in out.items(): (D / f"run-price/lengths-{arm}.json").write_text(json.dumps({"model": arm, "depth": d}, indent=1) + "\n")
