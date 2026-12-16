#!/usr/bin/env python3
"""Is every token a draft-head setting emits the model's own choice?

Speculative decoding with greedy verification emits, at each position, the target's argmax given the text so far; a
different drafter can only change which batch shape computes that argmax. This checks it directly:

  1. gen   <label> <out.json>: through the server on PORT (any drafter setting), generate greedy answers (thinking off)
           to the bench prompts and keep the token ids.
  2. force <plain.json-out> <gen.json>...: through a plain server (no drafter) on PORT, teacher-force each set of
           answers one token at a time and record, per position, the model's top-K log-probs.
  3. Report per set: positions where the emitted token is not the plain model's argmax, and for those the gap
     log p(argmax) - log p(emitted) in nats. A gap near 0 is a near-tie flipped by rounding; a real quality loss would
     show as tokens the model did not want (large gaps).

  PORT=8099 python3 force-check.py gen full gen-full.json
  PORT=8099 python3 force-check.py force report.json gen-nodraft.json gen-full.json gen-v64k.json
"""
import json, os, sys, urllib.request
from pathlib import Path

PORT = int(os.environ.get("PORT", "8099"))
N = int(os.environ.get("N_ANSWER", "512"))
K = 5
PROMPTS = Path.home() / "code/local-llm-benchmarks/benchmarks/yasakani/bench-prompts.json"
EXTRA = [  # more varied text than the 4 bench prompts: code, maths, a list, prose
    "Write a Python function that merges overlapping intervals, with tests.",
    "A train leaves at 14:35 and travels 312 km at 96 km/h. When does it arrive? Show the steps.",
    "List ten practical tips for reducing the power use of a home server, one line each.",
    "Write a short story (about 300 words) about a lighthouse keeper who finds a message in a bottle.",
]


def post(path, body, timeout=1800):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def prompt_tokens(text):
    tpl = post("/apply-template", {"messages": [{"role": "user", "content": text}],
                                   "chat_template_kwargs": {"enable_thinking": False}})["prompt"]
    return post("/tokenize", {"content": tpl, "add_special": True, "parse_special": True})["tokens"]


def prompts():
    return [p["prompt"] for p in json.load(open(PROMPTS))] + EXTRA


def gen(label, out):
    res = []
    for text in prompts():
        pt = prompt_tokens(text)
        r = post("/completion", {"prompt": pt, "n_predict": N, "temperature": 0.0, "cache_prompt": False,
                                 "return_tokens": True})
        res.append({"prompt": pt, "answer": r["tokens"]})
    json.dump({"label": label, "items": res}, open(out, "w"))
    print(f"{label}: {sum(len(i['answer']) for i in res)} tokens over {len(res)} prompts")


def force_one(pt, answer):
    out = []
    for i in range(len(answer)):
        r = post("/completion", {"prompt": pt + answer[:i], "n_predict": 1, "temperature": -1, "n_probs": K,
                                 "cache_prompt": True, "return_tokens": True})
        cp = r.get("completion_probabilities")
        out.append({str(t["id"]): t["logprob"] for t in cp[0]["top_logprobs"]} if cp else None)
    return out


def force(report, gens):
    rep = {}
    for g in gens:
        d = json.load(open(g))
        pos = skipped = flips = 0
        gaps, firsts = [], []
        for it in d["items"]:
            lp = force_one(it["prompt"], it["answer"])
            first = None
            for i, (tok, p) in enumerate(zip(it["answer"], lp)):
                if p is None:
                    skipped += 1
                    continue
                pos += 1
                top_id, top_lp = max(p.items(), key=lambda kv: kv[1])
                if int(top_id) != tok:
                    flips += 1
                    own = p.get(str(tok), min(p.values()))  # outside top-K: at most the K-th
                    gaps.append(top_lp - own)
                    first = i if first is None else first
            firsts.append(first)
        gaps.sort()
        rep[d["label"]] = {"positions": pos, "skipped": skipped, "not_argmax": flips, "gaps": gaps,
                           "first_flip_per_prompt": firsts}
        mx = f"{gaps[-1]:.4f}" if gaps else "-"
        print(f"{d['label']:10s} {pos} positions ({skipped} skipped): {flips} not the plain argmax"
              f" ({100 * flips / max(pos, 1):.2f}%), gap max {mx} nats, gaps {[round(x, 4) for x in gaps]}")
    json.dump(rep, open(report, "w"), indent=1)


if __name__ == "__main__":
    if sys.argv[1] == "gen":
        gen(sys.argv[2], sys.argv[3])
    else:
        force(sys.argv[2], sys.argv[3:])
