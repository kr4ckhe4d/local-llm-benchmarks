#!/usr/bin/env python3
"""misses.py RESULT.json...: prints every question graded wrong, with its answers and the reply. With several files, only the questions all of them got wrong. --loose prints right ones whose reply isn't exactly an answer."""
import importlib.util, json, sys
from pathlib import Path

s = importlib.util.spec_from_file_location("t", Path(__file__).with_name("picture-test.py")); t = importlib.util.module_from_spec(s); s.loader.exec_module(t); Q = {q["id"]: q for q in t.load()}
L = "--loose" in sys.argv; J = [{a["id"]: a for a in json.loads(Path(f).read_text())["answers"]} for f in sys.argv[1:] if f.endswith(".json")]
for i, q in Q.items():
    a = [j[i] for j in J if i in j]
    if not a or q["set"] == "eyechart" and not L and all(all(x.get("ok", [0])) for x in a): continue
    if q["set"] == "eyechart":
        if not L: [print(i, "|", " ".join(q["a"]), "|", x.get("reply", x.get("error")).replace("\n", " ")) for x in a]
        continue
    if L: [print(f"{i} | {q['q'][:110]!r} | {sorted(set(q['a']))[:4]} | {x['reply'][:140]!r}") for x in a if x.get("ok") and t.norm(x["reply"]) not in [t.norm(y) for y in q["a"]]]
    elif all(not x.get("ok") for x in a): print(f"{i} | {q['q'][:230]!r} | {sorted(set(q['a']))[:5]} | " + " || ".join(repr(x.get("reply", x.get("error"))[:110]) for x in a))
