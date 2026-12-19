#!/usr/bin/env python3
"""Long-context check for an OpenAI-compatible server (written for Radiance, which has no /tokenize).

For each size: a wikitext haystack of about that many tokens with five facts planted at 5/25/50/75/95% depth, then
  1. one request asking for all five (thinking off, greedy): prefill time (time to first token) and recall,
  2. the same haystack again asking for a 400-word summary: decode speed at that depth, and whether the prefix was
     reused (second time to first token).
Every size gets its own random tag at the start, so nothing is reused across sizes.

  needle.py --host http://127.0.0.1:8060 --model qwen4-iq6r --sizes 131072,262144,500000 --json out.json
"""
import argparse, json, pathlib, random, re, sys, time, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--host", required=True)
ap.add_argument("--model", required=True)
ap.add_argument("--sizes", default="131072,262144,393216,500000")
ap.add_argument("--text", default=str(pathlib.Path.home() / "llama.cpp/kld/wikitext-2-raw/wiki.train.raw"))
ap.add_argument("--summary-tokens", type=int, default=400)
ap.add_argument("--recall-tokens", type=int, default=200)
ap.add_argument("--effort", default="none")  # models with no thinking-off level (Glimmer: none falls back to the template's xhigh) need "low"  # models that cannot turn thinking off (Mistral 5) need more
ap.add_argument("--json")
a = ap.parse_args()
WIKI = pathlib.Path(a.text).read_text()

# label, subject, fact, key (matched in that label's answer line)
NEEDLES = [
    ("A", "the retry budget for the billing reconciler", "47 milliseconds", "47"),
    ("B", "the shard count for the sessions table", "312 shards", "312"),
    ("C", "the cutover date for the legacy auth path", "March 14th", "march 14"),
    ("D", "the max payload size for the ingest queue", "8193 kilobytes", "8193"),
    ("E", "the on-call rotation length for the platform team", "11 days", "11"),
]
DEPTHS = [0.05, 0.25, 0.50, 0.75, 0.95]


def chat(text, max_tokens):
    body = {"model": a.model, "messages": [{"role": "user", "content": text}], "max_tokens": max_tokens,
            "temperature": 0.0, "top_p": 1.0, "seed": 0, "stream": True, "stream_options": {"include_usage": True},
            **({"chat_template_kwargs": {"enable_thinking": False}} if a.effort == "none" else {}), "reasoning_effort": a.effort}
    req = urllib.request.Request(a.host + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": "Bearer none"})
    t0 = time.perf_counter(); t_first = t_last = None; usage = {}; chunks = 0; out = []; content = []
    with urllib.request.urlopen(req, timeout=7200) as r:
        for line in r:
            line = line.strip()
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                break
            ev = json.loads(data)
            if ev.get("usage"):
                usage = ev["usage"]
            for ch in ev.get("choices") or []:
                d = ch.get("delta") or {}
                piece = (d.get("content") or "") + (d.get("reasoning_content") or "")
                if piece:
                    now = time.perf_counter(); t_first = t_first or now; t_last = now; chunks += 1; out.append(piece)
                if d.get("content"):
                    content.append(d["content"])
    n = usage.get("completion_tokens") or chunks
    dec = (n - 1) / (t_last - t_first) if t_first and t_last and t_last > t_first and n > 1 else None
    return dict(prompt_tokens=usage.get("prompt_tokens"), completion_tokens=n,
                ttft=(t_first or time.perf_counter()) - t0, decode_tps=dec, text="".join(out),
                content="".join(content))


def haystack(n_chars, rng):
    start = rng.randrange(0, len(WIKI) - n_chars - 1)
    body = WIKI[start:start + n_chars]
    # plant each fact at the paragraph break nearest its depth
    cuts = []
    for d in DEPTHS:
        p = body.find("\n", int(d * len(body)))
        cuts.append(p if p >= 0 else int(d * len(body)))
    parts, prev = [], 0
    for c, (lab, subj, fact, _) in zip(cuts, NEEDLES):
        parts += [body[prev:c], f"\nNOTE: {subj} is {fact}.\n"]; prev = c
    parts.append(body[prev:])
    return "".join(parts)


rng = random.Random(0)
cal = chat("Repeat the word ok.\n\n" + WIKI[:60000], 1)
cpt = 60000 / cal["prompt_tokens"]
print(f"calibration: {cpt:.2f} characters a token", flush=True)
qs = "\n".join(f"{lab}: {subj}" for lab, subj, _, _ in NEEDLES)
res = {"host": a.host, "model": a.model, "chars_per_token": cpt, "sizes": []}
for size in [int(s) for s in a.sizes.split(",")]:
    hay = f"[{rng.getrandbits(64):x}] The following is a long document.\n\n" + haystack(int((size - 300) * cpt), rng)
    q = (hay + "\n\n---\n\nUsing only the NOTE lines in the document above, answer each item on its own line, "
         "starting with its letter, in a few words:\n" + qs)
    r1 = chat(q, a.recall_tokens)
    lines = {m.group(1): m.group(2).lower() for m in re.finditer(r"^\W*([A-E])\W+(.*)$", r1["content"] or r1["text"], re.M)}
    # graded on the answer alone when the server separates it from the thinking (thinking that quotes
    # the question would otherwise shadow the answer lines)
    hits = [bool(re.search(r"(?<!\d)" + re.escape(key) + r"(?!\d)", re.sub(r"[,*`]", "", lines.get(lab, ""))))
            for lab, _, _, key in NEEDLES]
    print(f"{r1['prompt_tokens']:8d} tok  prefill {r1['ttft']:7.1f} s ({r1['prompt_tokens'] / r1['ttft']:6.0f} tok/s)  "
          f"recall {sum(hits)}/5 {''.join('+' if h else '-' for h in hits)}", flush=True)
    r2 = chat(hay + "\n\n---\n\nWrite a 300-word summary of the document above.", a.summary_tokens)
    print(f"{'':8s}      summary: ttft {r2['ttft']:6.1f} s, decode {r2['decode_tps'] or 0:6.1f} tok/s over "
          f"{r2['completion_tokens']} tokens", flush=True)
    res["sizes"].append(dict(target=size, prompt_tokens=r1["prompt_tokens"], prefill_s=r1["ttft"],
                             prefill_tps=r1["prompt_tokens"] / r1["ttft"], recall=hits, answer=r1["text"],
                             summary_ttft=r2["ttft"], decode_tps=r2["decode_tps"],
                             summary_tokens=r2["completion_tokens"], summary=r2["text"][:600]))
    # the same numbers in engine-bench.py's shape, which the research site's engine cards chart
    res["prefill"] = [dict(prompt_tokens=x["prompt_tokens"], prefill_tps=x["prefill_tps"]) for x in res["sizes"]]
    res["depth"] = [dict(prompt_tokens=x["prompt_tokens"], decode_tps=x["decode_tps"]) for x in res["sizes"]]
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(res, indent=1))
