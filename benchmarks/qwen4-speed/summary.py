#!/usr/bin/env python3
"""One line per setup of a sweep folder: summary.py DIR [ARM ...]. Adds up every replay file of a setup (ARM.json, ARM-2.json, ARM-3.json; -own and -deep apart)."""
import json, re, sys
from pathlib import Path

d = Path(sys.argv[1]); groups = {}
for f in sorted(d.glob("*.json")):
    if f.name.endswith("-stats.json"): continue
    m = re.fullmatch(r"(.+?)(?:-([23]))?", f.stem); j = json.loads(f.read_text())
    if "rows" in j and (len(sys.argv) < 3 or re.sub(r"-(own|deep|t0)$", "", m[1]) in sys.argv[2:]): groups.setdefault(m[1], []).append(j)
print(f"{'setup':22}{'passes':>7}{'tok/s':>8}{'by pass':>18}{'ms/step':>9}{'tok/step':>9}{'drafted':>9}{'accepted':>9}{'cold s':>8}{'warm s':>8}{'s/turn':>8}")
for name, js in sorted(groups.items(), key=lambda x: -sum(j["gen"] for j in x[1]) / sum(j["decode_s"] for j in x[1])):
    gen, sec = sum(j["gen"] for j in js), sum(j["decode_s"] for j in js); c = {}
    for j in js:
        for k, v in j["counters"].items(): c[k.split("{")[0]] = c.get(k.split("{")[0], 0) + v
    acc, dr = c.get("radiance:draft_accepted_total", 0), c.get("radiance:draft_tokens_total", 0); steps = gen - acc
    warm = [r["ttft"] for j in js for r in j["rows"] if r["turn"]]; cold = [r["ttft"] for j in js for r in j["rows"] if not r["turn"]]
    # a follow-up turn as an agent sees it: the wait for the first token, then 220 tokens
    w = sum(warm) / max(1, len(warm))  # a run of single turns has no follow-ups
    print(f"{name:22}{len(js):7}{gen / sec:8.1f}{' '.join(f'{x:.0f}' for x in (j['tok_s'] for j in js)):>18}{1000 * sec / steps:9.2f}{gen / steps:9.2f}{dr / steps:9.2f}"
          f"{100 * acc / dr if dr else 0:8.0f}%{sum(cold) / len(cold):8.2f}{w:8.2f}{w + 220 * sec / gen:8.2f}")
