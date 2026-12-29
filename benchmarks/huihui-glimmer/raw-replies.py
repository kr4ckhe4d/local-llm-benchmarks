#!/usr/bin/env python3
"""raw-replies.py PORT LABEL [N]: the raw text of opening replies, special tokens included, to see where an invented tool name is written. Takes the prompts of name-odds.py up to `<|start|>assistant`,
samples N replies each (default 3, temperature 1, top-p 0.95, top-k 64, four at once) from /completion, and counts how the first tool call is headed and named."""
import collections, json, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
D = Path(__file__).resolve().parent; PORT, LAB = sys.argv[1:3]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 3
v = json.loads((Path.home() / "hf-src/glimmer-1.5-meta/tokenizer.json").read_text()); inv = {i: t for t, i in v["model"]["vocab"].items()}; inv.update({t["id"]: t["content"] for t in v["added_tokens"]}); ids = {t: i for i, t in inv.items()}
B = {b: chr(b) for b in list(range(33, 127)) + list(range(161, 173)) + list(range(174, 256))}; n = 0
for b in range(256):
    if b not in B: B[b] = chr(256 + n); n += 1
U = {c: b for b, c in B.items()}
def text(toks): return b"".join(inv[t].encode() if inv[t].startswith("<|") else bytes(U.get(c, 63) for c in inv[t]) for t in toks).decode(errors="replace")
def cut(t):   # prompt up to the reply: after the last user message
    s = ids["<|start|>"]; i = [k for k in range(len(t) - 1) if t[k] == s and inv[t[k + 1]] == "user"][-1]; j = next(k for k in range(i + 1, len(t)) if t[k] == s); return t[:j + 2]
P = {tuple(cut(x["tokens"])) for x in json.loads((D / "radiance/name-odds-prompts.json").read_text())}
def ask(p):
    b = {"prompt": list(p), "n_predict": 1500, "temperature": 1.0, "top_p": 0.95, "top_k": 64, "cache_prompt": True, "return_tokens": True, "stop": ["</atem:function_calls>"]}
    return text(json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}/completion", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=600))["tokens"])
with ThreadPoolExecutor(4) as e: R = list(e.map(ask, [p for p in P for _ in range(N)]))
c = collections.Counter(); ex = {}
for r in R:
    h = re.findall(r"to=([^\s<]*)<\|message\|>\s*<atem", r) or re.findall(r"to=([^\s<]*)<\|message\|>[^<]*$", r[:r.find("<atem")] if "<atem" in r else r); k = (h[-1] if h else "no header", (re.findall(r'invoke name="([^"]*)"', r) or ["no call"])[0]); c[k] += 1; ex.setdefault(k, r)
print(f"{LAB}: {len(R)} replies to {len(P)} prompts; (channel header, name in the call): count"); [print("  ", k, m) for k, m in c.most_common()]
for k, r in ex.items():
    if "exec" in k[1] or "exec" in k[0] or k[0] == "no header": print("---", k, "\n", r[-520:])
