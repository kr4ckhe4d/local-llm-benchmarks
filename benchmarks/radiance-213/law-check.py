#!/usr/bin/env python3
"""law-check.py PORT MODEL [N]: does drafting leave the model's own odds alone? (REF in the environment: the model's own questions and BF16 answers, in its tokens)
Four answers, each stopped where the model is least sure of its next words (after BF16's odds), are continued N times each (1500) at temperature 1 with nothing cut off, another seed every time,
six tokens a time, four at once. At every place, how often each token came
after the same beginning is compared with the odds the server states for it there: a chi-square over all beginnings that 40 or more replies share. Coupled drafting is meant to be exact, so p
should not be tiny (< 0.001). The first token of a reply is never drafted, the ones after it are."""
import json, math, os, sys, urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

port, model = sys.argv[1], sys.argv[2]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 1500
REF = json.load(open(os.environ["REF"]))["items"]


def start(it):   # (how unsure the next three words are, a very wide choice counting no more than one of three or four; how much of the answer comes before them)
    h = [min(1.2, -sum(math.exp(l) * l for l in t.values())) if t else 0.0 for t in it["top"]]; return max((sum(h[i:i + 3]), i) for i in range(4, len(h) - 3)) if len(h) > 7 else (0.0, 0)


ASK = sorted(range(len(REF)), key=lambda k: -start(REF[k])[0])[:4]; TEXT = {k: REF[k]["prompt_tokens"] + REF[k]["answer"][:start(REF[k])[1]] for k in ASK}


def ask(job):
    k, seed = job
    body = {"model": model, "prompt": TEXT[k], "n_predict": 6, "temperature": 1.0, "top_p": 1.0, "top_k": 0, "min_p": 0.0, "seed": seed, "n_probs": 20, "return_tokens": True, "cache_prompt": True}
    r = json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/completion", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=120))
    probs = [{t["id"]: t["logprob"] for t in p["top_logprobs"]} for p in r.get("completion_probabilities") or []]
    return k, list(zip(r["tokens"], probs)) if len(probs) == len(r["tokens"]) else None


def tail(x, d):   # the chance of a chi-square with d degrees of freedom above x (Wilson-Hilferty; d is large here)
    if d <= 0: return 1.0
    return 0.5 * math.erfc((((x / d) ** (1 / 3) - (1 - 2 / (9 * d))) / math.sqrt(2 / (9 * d))) / math.sqrt(2))


with ThreadPoolExecutor(4) as ex: out = list(ex.map(ask, [(k, 1000003 * k + s) for s in range(N) for k in ASK]))
bad = sum(t is None for _, t in out); out = [(k, t) for k, t in out if t]; cells = defaultdict(lambda: [defaultdict(int), defaultdict(float), 0])   # (question, beginning) -> how often each token came, its summed odds, replies
for k, toks in out:
    for i, (tok, top) in enumerate(toks):
        c = cells[(k, tuple(t for t, _ in toks[:i]))]; c[0][tok] += 1; c[2] += 1
        for t, lp in top.items(): c[1][t] += math.exp(lp)
stat = defaultdict(lambda: [0.0, 0, 0, 0])   # place in the reply -> chi-square, degrees of freedom, beginnings, replies
for (k, pre), (got, exp, n) in cells.items():
    if n < 40: continue
    big = {t: e for t, e in exp.items() if e >= 5}; rest = n - sum(big.values()); left = n - sum(got[t] for t in big); s = stat[len(pre)]
    x = sum((got[t] - e) ** 2 / e for t, e in big.items()); d = len(big) - 1
    if rest >= 5: x += (left - rest) ** 2 / rest; d += 1
    if d >= 1: s[0] += x; s[1] += d; s[2] += 1; s[3] += n
print(f"{len(out)} replies, {sum(len(t) for _, t in out)} tokens" + (f"; {bad} replies whose odds do not line up with their tokens left out" if bad else ""))
for i in sorted(stat): x, d, b, n = stat[i]; print(f"  token {i + 1:2}{' (never drafted)' if i == 0 else '':16} chi-square {x:7.1f} over {d:4} degrees of freedom, {b:3} beginnings, {n:5} replies: p = {tail(x, d):.3f}")
x, d = sum(s[0] for i, s in stat.items() if i), sum(s[1] for i, s in stat.items() if i); print(f"  drafted places together: chi-square {x:.1f} over {d} degrees of freedom, p = {tail(x, d):.3f}")
