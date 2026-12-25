#!/usr/bin/env python3
"""report.py: the write-up's tables (../../picture-test.md) from results/*.json, as markdown."""
import importlib.util, json, math, re
from pathlib import Path

s = importlib.util.spec_from_file_location("t", Path(__file__).with_name("picture-test.py")); t = importlib.util.module_from_spec(s); s.loader.exec_module(t); QS = {q["id"]: q for q in t.load()}
SETS = ["screens", "charts", "chartqa", "docvqa", "textvqa", "realworldqa"]; short = lambda m: re.sub(r"^muse-|-radiance|-256k|-vision|-abliterated", "", m)  # noqa: E731
J = {}
for f in sorted(t.R.glob("*.json")): j = json.loads(f.read_text()); J[j["model"], j["effort"], j.get("tokens", 0) or -j.get("again", 0)] = {**j, "by": {a["id"]: a for a in j["answers"]}}
right = lambda j, ks, only=None: sum(j["by"][q].get("ok", 0) for q in j["by"] if QS[q]["set"] in ks and (only is None or q in only))  # noqa: E731
total = lambda j, ks: sum(QS[q]["set"] in ks for q in j["by"])  # noqa: E731


def table(head, rows): print("| " + " | ".join(head) + " |\n|" + "|".join(["---"] + ["---:"] * (len(head) - 1)) + "|"); [print("| " + " | ".join(map(str, r)) + " |") for r in rows]; print()
def letters(j, k): return [[z, sum(a["ok"][i] for q, a in j["by"].items() if q.startswith("eyechart") and ("4k" in q) == k and "ok" in a)] for i, z in enumerate(QS["eyechart1"]["sizes"])]


def sign(a, b, ks):
    """Questions only a got right, only b got right, and the two-sided sign test's p."""
    c = [(a["by"][q].get("ok", 0), b["by"][q].get("ok", 0)) for q in a["by"] if q in b["by"] and QS[q]["set"] in ks]; x, y = sum(u > v for u, v in c), sum(u < v for u, v in c); n = x + y
    return x, y, min(1, 2 * sum(math.comb(n, i) for i in range(min(x, y) + 1)) / 2 ** n) if n else 1


off = sorted((j for (m, e, k), j in J.items() if e == "none" and not k), key=lambda j: -right(j, SETS))
print("### Thinking off\n"); table(["model", *SETS, "all", "share"], [[short(j["model"]), *(f"{right(j, [k])}/{total(j, [k])}" for k in SETS), f"{right(j, SETS)}/{total(j, SETS)}", f"{100 * right(j, SETS) / total(j, SETS):.0f}%"] for j in off])
print("### Letters: right codes of 3 by size in px\n")
for k in (False, True): table(["4K" if k else "full HD", *(f"{z} px" for z, _ in letters(off[0], k))], [[short(j["model"]), *(n for _, n in letters(j, k))] for j in off])
print("### Alone: seconds to the first token (tokens the picture and question take)\n"); table(["model", *off[0]["alone"], "seconds for all, four at once"], [[short(j["model"]), *(f"{v[0]:.2f} ({v[1]:,})" for v in j["alone"].values()), f"{j['wall']:.0f}"] for j in off])
on = [(j, J[j["model"], e, 0]) for e in ("low", "medium", "high") for j in off if (j["model"], e, 0) in J]
if on:   # "off" counts only the questions that were also asked with thinking on
    KS = [k for k in SETS if any(total(b, [k]) for _, b in on)]; mid = lambda v: sorted(v)[len(v) // 2]  # noqa: E731
    print("### Thinking off -> on, same questions\n"); table(["model", "effort", *KS, "all", "only off / only on right, p", "tokens written, median", "seconds a question, median"], [[short(a["model"]), b["effort"], *(f"{right(a, [k], b['by'])} -> {right(b, [k])} of {total(b, [k])}" for k in KS),
        f"{right(a, KS, b['by'])} -> {right(b, KS)} of {total(b, KS)}", "{} / {}, {:.2g}".format(*sign(a, b, KS)), f"{mid([x.get('out') or 0 for x in a['answers'] if x['id'] in b['by']])} -> {mid([x.get('out') or 0 for x in b['answers']])}",
        f"{mid([x.get('s') or 0 for x in a['answers'] if x['id'] in b['by']]):.1f} -> {mid([x.get('s') or 0 for x in b['answers']]):.1f}"] for a, b in on])
again = [j for (m, e, k), j in sorted(J.items()) if k < 0]
if again: print("### The same test again\n"); table(["model", "pass", *SETS, "all"], [[short(j["model"]), j.get("again", 0) + 1, *(f"{right(j, [k])}/{total(j, [k])}" for k in SETS), f"{right(j, SETS)}/{total(j, SETS)}"] for m in dict.fromkeys(j["model"] for j in again) for j in [J[m, "none", 0], *(x for x in again if x["model"] == m)]])
tok = [j for (m, e, k), j in sorted(J.items()) if k > 0]
if tok: print("### Picture budget\n"); table(["model", "image_tokens", *SETS, "all"], [[short(j["model"]), j["tokens"] or "default", *(f"{right(j, [k])}/{total(j, [k])}" for k in SETS), f"{right(j, SETS)}/{total(j, SETS)}"] for m in {j["model"] for j in tok} for j in [J[m, "none", 0], *(x for x in tok if x["model"] == m)]]); [print(short(j["model"]), j["tokens"], "HD", letters(j, False), "4K", letters(j, True), "alone", j["alone"]) for j in tok]
print("### Against the best, thinking off, all six sets\n"); table(["model", "only the best right", "only this one right", "p"], [[short(j["model"]), *sign(off[0], j, SETS)[:2], f"{sign(off[0], j, SETS)[2]:.2g}"] for j in off[1:]])
V = [json.loads(f.read_text()) for f in sorted((t.R / "video").glob("*.json"))]
if V:
    kinds = {"screen recording": "screen", "moving shapes": "shapes", "driving game": "coast"}
    print("### Video\n"); table(["model", "effort", *kinds, "all", "tokens a clip", "seconds alone"], [[short(j["model"]), j["effort"], *(f"{sum(a.get('ok', 0) for a in j['answers'] if a['id'].startswith(k))}/{sum(a['id'].startswith(k) for a in j['answers'])}" for k in kinds.values()), f"{sum(a.get('ok', 0) for a in j['answers'])}/{len(j['answers'])}",
        ", ".join(str(next((a["in"] for a in j["answers"] if a["id"].startswith(k) and "in" in a), "-")) for k in kinds.values()), ", ".join(str(v) for v in j["alone"].values())] for j in V])
