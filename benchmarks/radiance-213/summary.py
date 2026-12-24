#!/usr/bin/env python3
"""summary.py: every number of the write-ups from the result folders, each model as served on 2026-12-24 (run-now) beside its best setup on 2.13.0 (run-best, run-acc)."""
import json, re, subprocess
from pathlib import Path

D = Path(__file__).resolve().parent; B = D.parent
REF = {"ink": B / "inkling-radiance/chat-ref-bf16.json", "hink": B / "huihui-radiance/chat-ref-bf16-inkling.json", "gem": B / "gemma4-12b-radiance/chat-ref-bf16-k20.json"}
sh = lambda *a: subprocess.run([str(x) for x in a], capture_output=True, text=True).stdout.strip()  # noqa: E731


def bench(f):
    j = json.loads(f.read_text()); out = []
    def walk(x, p=""):
        if isinstance(x, dict): [walk(v, f"{p}.{k}") for k, v in x.items()]
        elif isinstance(x, list) and x and isinstance(x[0], dict): [walk(v, f"{p}[{i}]") for i, v in enumerate(x)]
        else: out.append((p, x))
    walk(j); return [(p, x) for p, x in out if re.search(r"tok_s|ttft|aggregate|tokens$|decode", p) and not isinstance(x, (list, str))]


for m in REF:
    print(f"\n######## {m}"); arms = [p for r in ("run-now", "run-best", "run-acc") if (D / r).is_dir() for p in sorted((D / r).iterdir()) if p.name.split("-")[0] == m]
    timed = [p for p in arms if list(p.glob("replay-*.json"))]
    if len(timed) > 1: print(sh("python3", B / "huihui-qwen4-speed/table.py", *(f"../radiance-213/{p.relative_to(D)}" for p in timed)))
    for p in arms:
        log = (p / "child.log").read_text() if (p / "child.log").exists() else ""; r = re.search(r"ready after ([\d.]+) s", log)
        print(f"-- {p.relative_to(D)}: ready after {r[1] if r else '?'} s")
        for f in sorted(p.glob("kld-*.json")): print("   KLD:", sh("python3", B / "chat-kld.py", "cmp", REF[m], f).replace("\n", "\n        "))
        for f in sorted(p.glob("law-*.txt")): print("   law:", f.read_text().strip().splitlines()[-1])
    k = [f for p in arms for f in sorted(p.glob("kld-*.json"))]
    if len(k) > 1: print("   paired, new against old:", sh("python3", B / "qwen4-speed/kld-paired.py", REF[m], k[-1], k[0]))
