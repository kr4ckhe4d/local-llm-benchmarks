#!/usr/bin/env python3
"""Measure a Radiance server serving Qwen4-35B-A3B IQ6R and write Hyperloom's InferenceX-shaped report.

  radbench.py URL MODEL OUT.json [--quick]

Objective (output_throughput): single-stream decode tok/s, the way the router is used. The 4 bench prompts
(bench-prompts.json, as engine-bench.py) x 2 runs, 512 tokens each, sampled as the router serves it (temp 1.0, top-p 0.95, top-k 20, a fixed seed per prompt), thinking off, MTP drafting on, timed
from the client: (completion tokens - 1) / (last token time - first token time), token-weighted.

Quality gate (fail-closed, every check must hold):
  kld     teacher-forced along the Qwen4 BF16 chat reference (chat-ref-bf16.json, 32 prompts x 160 tokens, top-20),
          the chat-kld.py method: mean KL(ref || test) over the reference's top-20 and top-1 agreement.
          IQ6R with RADIANCE_HC_QUANT_E4M3 measured 0.0283 (+/- 0.0016) and 95.8%.
  draft   greedy answers generated with drafting on (8 reference prompts x 192 tokens) re-scored one token at a
          time: the share of positions where the generated token is the model's own argmax. A drafter whose
          verification is broken lets wrong tokens through and drops it; numerics alone flip only near-ties.
  prefill an ~8K-token prompt, 1 output token, twice (mean; after one unmeasured warm-up): must stay above a floor,
          so decode is not bought with prefill. Stock 2.9.0 here: 11.4-12.1K tok/s warm.
  text    every decode answer must be non-empty and not a repeated loop.
Limits are calibrated on the stock build (2.9.0) and fixed in LIMITS below.
"""
import json, math, pathlib, random, sys, time, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
# Stock build (2.9.0, this script, 2026-12-17): decode 366.1 tok/s, KLD 0.02831, top-1 95.95%, draft agreement 97.85%
# (1536 positions, SE ~0.36 pt), prefill ~8K 11.4-12.1K tok/s warm (a second check: 361 / 0.01794 in --quick mode). KLD limit = stock + 2 x its paired SE (0.0016); top-1 and draft about 3 and 5 SE under.
LIMITS = {"kld": 0.0315, "top1_pct": 95.0, "draft_agree_pct": 96.0, "prefill_tps": 10000.0}
URL, MODEL, OUT = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
QUICK = "--quick" in sys.argv
NOTHINK = {"enable_thinking": False}


def post(path, body, timeout=900):
    req = urllib.request.Request(URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


# The router's sampling (radiance/qwen4-35B-A3B-iq6r.yaml): the decode the agents tune is the one chats use.
SAMPLED = {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0}
GREEDY = {"temperature": 0.0, "top_p": 1.0}


def chat(text, max_tokens, sampling=GREEDY, seed=0):
    """One streamed chat request: completion tokens, ttft, decode rate, text."""
    body = {"model": MODEL, "messages": [{"role": "user", "content": text}], "max_tokens": max_tokens,
            **sampling, "seed": seed, "stream": True, "stream_options": {"include_usage": True},
            "chat_template_kwargs": NOTHINK, "reasoning_effort": "none"}
    req = urllib.request.Request(URL + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t0 = time.perf_counter(); t_first = t_last = None; usage = {}; chunks = 0; out = []
    with urllib.request.urlopen(req, timeout=900) as r:
        for line in r:
            line = line.strip()
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                break
            ev = json.loads(data)
            usage = ev.get("usage") or usage
            for ch in ev.get("choices") or []:
                d = ch.get("delta") or {}
                piece = (d.get("content") or "") + (d.get("reasoning_content") or "")
                if piece:
                    now = time.perf_counter(); t_first = t_first or now; t_last = now; chunks += 1; out.append(piece)
    n = usage.get("completion_tokens") or chunks
    dec = (n - 1) / (t_last - t_first) if t_first and t_last and t_last > t_first and n > 1 else 0.0
    return dict(prompt_tokens=usage.get("prompt_tokens"), completion_tokens=n,
                ttft=(t_first or time.perf_counter()) - t0, decode_tps=dec, text="".join(out))


def looped(text):
    """True when the answer is mostly one short span repeated (a sign of broken numerics)."""
    if len(text) < 400:
        return False
    tail = text[-400:]
    return any(tail.count(tail[-w:]) * w > 300 for w in (8, 16, 32, 64))


def decode():
    prompts = json.loads((HERE / "bench-prompts.json").read_text())
    rows, bad = [], []
    for run in range(1 if QUICK else 2):
        for i, p in enumerate(prompts):
            r = chat(p["prompt"], 512, SAMPLED, 1000 + i); t = r.pop("text"); r["name"] = p["name"]; rows.append(r)
            if run == 0:
                r["sample"] = t[:300]
            if not t.strip() or looped(t):
                bad.append(p["name"])
            print(f"decode  {p['name']:8s} run {run}  {r['completion_tokens']:4d} tok  {r['decode_tps']:6.1f} tok/s",
                  flush=True)
    tok = sum(r["completion_tokens"] - 1 for r in rows)
    sec = sum((r["completion_tokens"] - 1) / r["decode_tps"] for r in rows if r["decode_tps"])
    return (tok / sec if sec else 0.0), rows, bad


def prefill():
    words = " ".join(json.loads((HERE / "chat-ref-bf16.json").read_text())["items"][i]["prompt"] for i in range(32))
    body = (f"[{random.getrandbits(64):x}] Summarise the following notes in one paragraph.\n\n" + (words + "\n") * 14)
    r = chat(body, 1)
    return r["prompt_tokens"] / r["ttft"] if r["prompt_tokens"] and r["ttft"] > 0 else 0.0, r["prompt_tokens"]


def prefill2():
    """The median of two (each prompt starts with its own nonce, so no prefix is reused)."""
    a, b = prefill(), prefill()
    return (a[0] + b[0]) / 2, a[1]


def top(resp):
    cp = resp.get("completion_probabilities")
    return {str(t["id"]): t["logprob"] for t in cp[0]["top_logprobs"]} if cp else None


def force(ptoks, toks, k):
    """Teacher-force: for each position i, the prompt plus toks[:i] in, one token out with its top-k."""
    return [top(post("/completion", {"prompt": ptoks + toks[:i], "n_predict": 1, "temperature": 0.0, "n_probs": k,
                                      "cache_prompt": True, "return_tokens": True})) for i in range(len(toks))]


def kld(ref):
    klds, agree = [], 0
    items = ref["items"][::4] if QUICK else ref["items"]
    for n, it in enumerate(items):
        got = force(it["prompt_tokens"], it["answer"], ref["k"])
        for rp, tp in zip(it["top"], got):
            if rp is None or tp is None:
                continue  # probabilities withheld mid-character
            floor = min(tp.values())
            klds.append(max(sum(math.exp(lr) * (lr - tp.get(t, floor)) for t, lr in rp.items()), 0.0))
            agree += max(rp, key=rp.get) == max(tp, key=tp.get)
        print(f"kld     [{n + 1:2}/{len(items)}] running mean {sum(klds) / len(klds):.5f}", flush=True)
    return sum(klds) / len(klds), 100.0 * agree / len(klds), len(klds)


def draft_check(ref):
    same = total = 0
    for it in ref["items"][:4 if QUICK else 8]:
        gen = post("/completion", {"prompt": it["prompt_tokens"], "n_predict": 192, "temperature": 0.0,
                                   "cache_prompt": False, "return_tokens": True})["tokens"]
        for t, tp in zip(gen, force(it["prompt_tokens"], gen, 1)):
            if tp is None:
                continue
            total += 1; same += int(max(tp, key=tp.get)) == t
    return 100.0 * same / max(total, 1), total


def main():
    ref = json.loads((HERE / "chat-ref-bf16.json").read_text())
    chat("Say hi.", 8)  # warm-up
    # The first sampled answer of a load decodes at a varying, lower rate (214 and 408 vs 418 tok/s steady, two loads on
    # 2026-12-17): one full sampled answer, not timed, before the timed ones.
    chat(json.loads((HERE / "bench-prompts.json").read_text())[0]["prompt"], 512, SAMPLED, 999)
    prefill()  # the first long prompt after a load is cold (3.0K to 11.4K tok/s against ~11.7K warm), not measured
    tps, rows, bad = decode()
    pf, pf_tok = prefill2()
    print(f"prefill {pf_tok} tok at {pf:.0f} tok/s", flush=True)
    m_kld, top1, npos = kld(ref)
    agree, ndraft = draft_check(ref)
    gate = {"kld": round(m_kld, 6), "top1_pct": round(top1, 3), "kld_positions": npos,
            "draft_agree_pct": round(agree, 3), "draft_positions": ndraft, "prefill_tps": round(pf, 1),
            "bad_answers": bad, "limits": LIMITS}
    fails = [k for k, ok in (("kld", m_kld <= LIMITS["kld"]), ("top1_pct", top1 >= LIMITS["top1_pct"]),
                             ("draft_agree_pct", agree >= LIMITS["draft_agree_pct"]),
                             ("prefill_tps", pf >= LIMITS["prefill_tps"]), ("text", not bad)) if not ok]
    gate["passed"] = not fails
    gate["failed"] = fails
    report = {"framework": "custom", "workload_kind": "scriptable", "throughput_unit": "tokens/s",
              "output_throughput": round(tps, 2), "quality_gate": gate,
              "decode_rows": rows, "metric_note": "single-stream decode tok/s, greedy, 512 tokens, MTP drafting on"}
    OUT.write_text(json.dumps(report, indent=1))
    print(f"== decode {tps:.1f} tok/s; KLD {m_kld:.5f}, top-1 {top1:.2f}%, draft agreement {agree:.2f}%, "
          f"prefill {pf:.0f} tok/s; gate {'passed' if not fails else 'FAILED: ' + ', '.join(fails)}", flush=True)


if __name__ == "__main__":
    main()
