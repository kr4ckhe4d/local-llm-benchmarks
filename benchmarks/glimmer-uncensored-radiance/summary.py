#!/usr/bin/env python3
"""Table of glimmer-sweep.py's replays: summary.py DIR ARM [ARM ...]. All sets of turns of an arm (ARM.json, ARM-2.json, ...) are pooled.
tok/s has a bootstrap error over the conversations; ms a step is writing time / (tokens - accepted drafts), which hardly varies between runs.
The last column is the speed relative to the first arm on the conversations both have run, with a 95% interval (paired bootstrap)."""
import json, random, sys
from pathlib import Path

d = Path(sys.argv[1]); random.seed(1)
print(f"{'setup':14}{'replies':>8}{'tok/s':>8}{'+-':>6}{'tokens/step':>13}{'ms/step':>9}{'accepted':>10}{'first token cold':>18}{'warm':>7}{'against the first':>25}")
base = None
for arm in sys.argv[2:]:
    runs = [json.loads(p.read_text()) for p in sorted(d.glob(f"{arm}.json")) + sorted(d.glob(f"{arm}-[0-9].json"))]
    if not runs: print(f"{arm:14} no runs"); continue
    rows = [(f"{i}{r['task']}", r) for i, x in enumerate(runs) for r in x["rows"] if r["gen"] > 1 and r["decode"] > 0]
    conv = {}
    for k, r in rows: conv.setdefault(k, []).append(r)
    rate = lambda rs: sum(r["gen"] - 1 for r in rs) / sum(r["decode"] for r in rs)  # noqa: E731
    boot = [rate([r for k in random.choices(list(conv), k=len(conv)) for r in conv[k]]) for _ in range(2000)]; m = sum(boot) / len(boot)
    se = (sum((b - m) ** 2 for b in boot) / len(boot)) ** 0.5
    pick = lambda s: sum(next((v for k, v in x["counters"].items() if k.startswith("radiance:" + s)), 0) for x in runs)  # noqa: E731
    gen, acc, dr = sum(r["gen"] - 1 for _, r in rows), pick("draft_accepted_total"), pick("draft_tokens_total")
    steps = gen - acc; cold = [r["ttft"] for _, r in rows if r["turn"] == 0]; warm = [r["ttft"] for _, r in rows if r["turn"] > 0]
    vs = ""; base = base or conv; both = sorted(set(base) & set(conv))
    if conv is not base and both:
        q = lambda ks: rate([r for k in ks for r in conv[k]]) / rate([r for k in ks for r in base[k]])  # noqa: E731
        b2 = sorted(q(random.choices(both, k=len(both))) for _ in range(2000)); vs = f"{q(both):10.2f}x ({b2[50]:.2f}-{b2[1949]:.2f})"
    print(f"{arm:14}{len(rows):8}{rate([r for _, r in rows]):8.1f}{se:6.1f}{gen / steps:13.2f}{1000 * sum(r['decode'] for _, r in rows) / steps:9.2f}"
          f"{f'{100 * acc / max(1, dr):.0f}%':>10}{sum(cold) / len(cold):16.2f} s{sum(warm) / max(1, len(warm)):6.2f}{vs:>25}")
