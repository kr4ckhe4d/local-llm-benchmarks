#!/usr/bin/env python3
"""Teacher-forced top-K log-probs deep into a long context, through a running llama-server.

llama-perplexity cannot score Qwen4 past ~16K context on this 30 GB box (it holds the logits of half the context in
host memory), so this checks long-context kernels the way chat-kld.py does: a PREFIX of wikitext tokens is prefilled
once, then the next tokens are forced in steps of 1 (decode-shaped passes) and then of 3 (MTP-verify-shaped passes);
each step returns the next token's top-K log-probs (temperature -1: raw softmax).

  longkld.py run --host http://127.0.0.1:8099 --out dense.json
  longkld.py cmp dense.json sparse.json      # KL(a || b) over a's top-K, top-1 agreement, per step size
"""
import argparse, json, math, sys, time, urllib.request

WIKI = "/home/nipuna/llama.cpp/kld/wikitext-2-raw/wiki.test.raw"
K = 20


def post(host, path, body, timeout=1800):
    req = urllib.request.Request(host + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def run(a):
    text = open(WIKI, encoding="utf-8").read()
    toks = post(a.host, "/tokenize", {"content": text, "add_special": True})["tokens"]
    need = a.prefix + a.n1 + 3*a.n3 + 1
    if len(toks) < need:
        sys.exit(f"wikitext has {len(toks)} tokens, need {need}")
    out = {"prefix": a.prefix, "pos": [], "step": [], "probs": []}
    t0 = time.time()
    pos = a.prefix
    for step, n in ((1, a.n1), (3, a.n3)):
        for i in range(n):
            pos += step
            r = post(a.host, "/completion", {"prompt": toks[:pos], "n_predict": 1, "temperature": -1, "n_probs": K,
                                             "cache_prompt": True})
            cp = r.get("completion_probabilities")
            out["pos"].append(pos); out["step"].append(step)
            out["probs"].append({str(t["id"]): t["logprob"] for t in cp[0]["top_logprobs"]} if cp else None)
            if len(out["pos"]) in (1, 2) or len(out["pos"]) % 50 == 0:
                tm = r.get("timings", {})
                print(f"{len(out['pos'])} pos {pos} step {step}: prompt_n {tm.get('prompt_n')} "
                      f"{time.time() - t0:.0f}s", flush=True)
    json.dump(out, open(a.out, "w"))
    print(f"wrote {a.out}: {len(out['pos'])} positions in {time.time() - t0:.0f}s")


def cmp(a):
    x, y = json.load(open(a.a)), json.load(open(a.b))
    assert x["pos"] == y["pos"]
    for step in (1, 3):
        kl, top1, n, skip = [], 0, 0, 0
        for p, q, s in zip(x["probs"], y["probs"], x["step"]):
            if s != step:
                continue
            if not p or not q:
                skip += 1; continue
            floor = min(q.values())
            kl.append(sum(math.exp(lp) * (lp - q.get(t, floor)) for t, lp in p.items()))
            top1 += max(p, key=p.get) == max(q, key=q.get); n += 1
        kl.sort()
        print(f"step {step}: n {n} (skipped {skip})  mean KL {sum(kl)/n:.6f}  median {kl[n//2]:.6f}  "
              f"max {kl[-1]:.6f}  top-1 same {100*top1/n:.2f}%")


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
r = sub.add_parser("run")
r.add_argument("--host", default="http://127.0.0.1:8099")
r.add_argument("--out", required=True)
r.add_argument("--prefix", type=int, default=70000)
r.add_argument("--n1", type=int, default=150)
r.add_argument("--n3", type=int, default=150)
c = sub.add_parser("cmp")
c.add_argument("a"); c.add_argument("b")
a = ap.parse_args()
run(a) if a.cmd == "run" else cmp(a)
