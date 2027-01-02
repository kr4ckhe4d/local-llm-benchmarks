#!/usr/bin/env python3
"""The BF16 reference for ../chat-kld.py, made on a running Radiance: make-ref.py PORT OUT.json. Each of its 32 prompts is answered greedily (160 tokens, thinking off), and the top 20
log-probabilities come from that same pass: the model is its own reference, so forcing it along its own answer a token at a time, as chat-kld.py does, gives the same numbers up to rounding (KLD 0.0002 between the two ways over 12 positions). Here that would
take two hours: without a prefix cache every forced token reads the prompt again, with all experts crossing PCIe. CHECK (12) positions of the first answer are forced as well, to compare."""
import importlib, json, math, os, sys, time
port, out = sys.argv[1:]; os.environ.update(PORT=port, K="20", FORCE_TEMP="0"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + "/.."); C = importlib.import_module("chat-kld")
items = []; t0 = time.time(); N = int(os.environ.get("CHECK", 12))
for t in C.PROMPTS:
    p = {"prompt": t, "prompt_tokens": C.prompt_tokens(t)}
    r = C.post("/completion", {"prompt": p["prompt_tokens"], "n_predict": 160, "temperature": 0.0, "cache_prompt": False, "return_tokens": True, "n_probs": 20}); a = r["tokens"]
    top = [{str(x["id"]): x["logprob"] for x in c["top_logprobs"]} if c.get("top_logprobs") else None for c in r["completion_probabilities"]]
    if len(top) != len(a): print(f"  {len(a)} tokens but {len(top)} sets of probabilities", flush=True); n = min(len(a), len(top)); a, top = a[:n], top[:n]
    bad = sum(1 for x, d in zip(a, top) if d and max(d, key=d.get) != str(x))
    items.append({**p, "answer": a, "top": top}); print(f"{len(items)}/32 {len(a)} tokens, {bad} not the top choice, {time.time()-t0:.0f} s: {r['content'][:80]!r}", flush=True)
    if len(items) == 1 and N:
        f = C.force(p["prompt_tokens"], a[:N]); d = [abs(x[k] - y[k]) for x, y in zip(f, top) if x and y for k in x if k in y and x[k] > -8]
        kl = [sum(math.exp(y[k]) * (y[k] - x.get(k, min(x.values()))) for k in y) for x, y in zip(f, top) if x and y]
        print(f"  check, forced against written, {N} positions: mean KLD {sum(kl)/len(kl):.6f}, largest difference of a log-probability above -8: {max(d):.4f}", flush=True)
json.dump({"label": "agnes-3.1-flash-BF16", "model": "Agnes-AI/Agnes-3.1-Flash on Radiance", "k": 20, "items": items}, open(out, "w"))
