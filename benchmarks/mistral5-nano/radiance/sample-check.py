#!/usr/bin/env python3
"""Does drafting change what the model samples? The same open-ended prompts many times at the model's own sampling (temperature 1).

    sample-check.py run HOST OUT.json [N]      N samples (default 400) of 16 tokens for each prompt, 4 at once
    sample-check.py cmp OFF.json ON.json       are the two sets draws from one distribution?

cmp takes, for every prompt and position, how often each item (a digit, or a word) came up in either set, sums a chi-square over them and
compares it with 2,000 random relabellings of the samples: p says how often chance alone gives a difference that large.
"""
import collections, json, os, random, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

PROMPTS = {
    "digits": "Random digits, one a time: 7 2 9 0 4 1 8 8 3 5 6 2 9 1 0 4 7 3 5 6 1 9 2 0 8 4 7 5 3 1 6",
    "story": "Once upon a time, in a village at the edge of the forest, there lived",
    "code": "def parse_config(path):\n    \"\"\"Read the settings file and return a dict.\"\"\"\n",
    "list": "Ten things to pack for a camping trip: a tent, a sleeping bag, matches,",
}


def ask(a):
    host, prompt = a
    r = urllib.request.Request(f"{host}/v1/completions", json.dumps({"model": os.environ.get("MODEL", "mistral5"), "prompt": prompt, "max_tokens": 16,
        "temperature": 1.0, "top_p": 1.0, "min_p": 0.005, "seed": random.randrange(2**31)}).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=120))["choices"][0]["text"]


def drafts(host):
    t = urllib.request.urlopen(f"{host}/metrics", timeout=10).read().decode()
    return {k: sum(float(x) for x in re.findall(rf"^radiance:draft_{k}_total\S* (\S+)$", t, re.M)) for k in ("tokens", "accepted")}


def items(name, text): return (re.findall(r"\d", text) if name == "digits" else re.findall(r"\s*\w+|\s*[^\w\s]|\s+", text))[:10]


def stat(cols, half):
    """chi-square summed over positions; cols = per position [item index per sample]; half = set of samples in the first group"""
    s = 0.0
    for col in cols:
        a, b = collections.Counter(), collections.Counter()
        for i, x in enumerate(col): (a if half[i] else b)[x] += 1
        na, nb = sum(a.values()), sum(b.values())
        for x in a.keys() | b.keys():
            t = a[x] + b[x]; ea, eb = t * na / (na + nb), t * nb / (na + nb); s += (a[x] - ea) ** 2 / ea + (b[x] - eb) ** 2 / eb
    return s


if sys.argv[1] == "run":
    host, out, n = sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 400
    before = drafts(host); res = {}
    with ThreadPoolExecutor(4) as ex:
        for k, p in PROMPTS.items(): res[k] = list(ex.map(ask, [(host, p)] * n))
    after = drafts(host); d = {k: after[k] - before[k] for k in after}
    json.dump({"samples": res, "drafts": d}, open(out, "w")); print(f"{n} samples of each of {len(PROMPTS)} prompts; drafted {d['tokens']:.0f} tokens, accepted {d['accepted']:.0f}")
else:
    A, B = (json.load(open(f)) for f in sys.argv[2:4]); rng = random.Random(1); print("drafts accepted:", A["drafts"]["accepted"], "against", B["drafts"]["accepted"])
    for k in PROMPTS:
        rows = [items(k, t) for t in A["samples"][k]] + [items(k, t) for t in B["samples"][k]]; na = len(A["samples"][k])
        common = [{x for x, c in collections.Counter(r[i] for r in rows if len(r) > i).items() if c >= 10} for i in range(10)]
        cols = [[(r[i] if len(r) > i and r[i] in common[i] else "other") for r in rows] for i in range(10)]
        lab = [i < na for i in range(len(rows))]; real = stat(cols, lab); worse = 0
        for _ in range(R := int(sys.argv[4]) if len(sys.argv) > 4 else 2000):
            rng.shuffle(lab); worse += stat(cols, lab) >= real
        print(f"{k:8} chi-square {real:7.1f} over {sum(len(set(c)) - 1 for c in cols)} free cells, p = {(worse + 1) / (R + 1):.3f}")
