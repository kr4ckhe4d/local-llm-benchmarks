#!/usr/bin/env python3
"""Does the model compute the same while it writes (several drafts checked in one step) as when it reads the same text? write-check.py HOST OUT.json

The usual accuracy check (../chat-kld.py) asks for one token at a time, so it only ever tests reading. Here the server writes 32 replies with its drafter on (every
second one greedy, the others sampled as the preset samples) and reports each token's top-20 log-probabilities, which come from the steps that check the drafts.
Then the same replies are read back one token further at a time and the two sets are compared position by position: a mistake in the state a step of many drafts leaves
behind, or in how a step of few drafts picks it up, would show as a drift. TOKENS a reply (default 256); four replies are read back at once.
REPEAT=1: each question is asked a second time after its answer, so the model mostly writes that answer again and nearly every step carries as many drafts as it may."""
import json, math, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOST, OUT = sys.argv[1], sys.argv[2]; N = int(os.environ.get("TOKENS", 256)); MODEL = os.environ.get("MODEL", "qwen4")
REF = json.load(open(os.environ.get("REF") or Path(__file__).resolve().parent.parent / "qwen4-q6-quality/chat-ref-bf16.json"))["items"]   # REF: another model's questions, in its own tokens


def ask(i):
    p = REF[i]["prompt_tokens"]
    if not os.environ.get("REPEAT"): return p
    j = p.index(p[0], 1)                                     # the second <|im_start|>, where the question begins: before it stand <|im_end|> and a line break
    return p + REF[i]["answer"] + p[j - 2:]


def post(body):
    r = urllib.request.Request(HOST + "/completion", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=600))


def tops(r): return [{t["id"]: t["logprob"] for t in p["top_logprobs"]} if p and p.get("top_logprobs") else None for p in r.get("completion_probabilities") or []]


def write(i):
    how = {"temperature": 0.0} if i % 2 == 0 or os.environ.get("REPEAT") else {"seed": 1000 + i}
    r = post({"model": MODEL, "prompt": ask(i), "n_predict": N, "n_probs": 20, "return_tokens": True, "cache_prompt": False, **how})
    return {"i": i, "tokens": r["tokens"], "wrote": tops(r)}


def read(x):
    p = ask(x["i"]); x["read"] = []
    for k in range(len(x["wrote"])):
        t = tops(post({"model": MODEL, "prompt": p + x["tokens"][:k], "n_predict": 1, "temperature": 0.0, "n_probs": 20, "return_tokens": True, "cache_prompt": True}))
        x["read"].append(t[0] if t else None)
    return x


t0 = time.time(); items = [write(i) for i in range(len(REF))]; t1 = time.time()
if any(len(x["wrote"]) != len(x["tokens"]) for x in items): print("   replies whose probabilities do not line up with their tokens:", [(x["i"], len(x["tokens"]), len(x["wrote"])) for x in items if len(x["wrote"]) != len(x["tokens"])])
with ThreadPoolExecutor(4) as pool: items = list(pool.map(read, items))
json.dump(items, open(OUT, "w")); kl, same, late, skipped = [], 0, [], 0
for x in items:
    for k, (r, w) in enumerate(zip(x["read"], x["wrote"])):
        if not r or not w: skipped += 1; continue
        floor = min(w.values()); d = max(0.0, sum(math.exp(lp) * (lp - w.get(t, floor)) for t, lp in r.items())); kl.append(d); same += max(r, key=r.get) == max(w, key=w.get)
        if k >= N // 2: late.append(d)
s = sorted(kl); m = sum(kl) / len(kl); sd = math.sqrt(sum((v - m) ** 2 for v in kl) / (len(kl) - 1))
print(f"writing against reading: {len(kl)} positions ({skipped} skipped), mean KLD {m:.6f} +/- {sd / math.sqrt(len(kl)):.6f}, median {s[len(s) // 2]:.6f}, 99% {s[int(.99 * len(s))]:.6f}, "
      f"second half of the replies {sum(late) / max(1, len(late)):.6f}; same top token {100 * same / len(kl):.2f}%; written in {t1 - t0:.0f} s, read in {time.time() - t1:.0f} s")
