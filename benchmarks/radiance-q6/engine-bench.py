#!/usr/bin/env python3
"""Engine-neutral speed test over the OpenAI chat API, timed from the client, so llama-server and Radiance are
measured the same way.

  engine-bench.py --host URL --model ID [--tests decode,prefill,depth,conc] [--json out.json]

decode   the 4 bench prompts (yasakani/bench-prompts.json) x RUNS, 512 tokens, greedy, thinking off, one stream.
         Decode rate = (completion tokens - 1) / (last token time - first token time).
prefill  a wikitext prompt of ~2K/8K/32K/64K tokens, 1 output token: prompt tokens / time to first token. Each prompt
         starts with a random nonce so no prefix cache can serve it.
depth    the same long prompts, then 256 tokens of output: decode rate at that context depth.
conc     1, 2 and 4 streams at once, each a bench prompt with 512 tokens: total completion tokens / wall time.
"""
import argparse, json, pathlib, random, statistics, threading, time, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--host", required=True)
ap.add_argument("--model", required=True)
ap.add_argument("--tests", default="decode,prefill,depth,conc")
ap.add_argument("--runs", type=int, default=2)
ap.add_argument("--depths", default="2048,8192,32768,65536")
ap.add_argument("--conc", default="1,2,4")
ap.add_argument("--text", default=str(pathlib.Path.home() / "llama.cpp/kld/wikitext-2-raw/wiki.test.raw"))
ap.add_argument("--key", default="none")
ap.add_argument("--kwargs", default='{"enable_thinking": false}', help="chat_template_kwargs as JSON (Inkling: {\"reasoning_effort\": 0})")
ap.add_argument("--json")
a = ap.parse_args()
HERE = pathlib.Path(__file__).resolve().parent
PROMPTS = json.loads((HERE.parent / "yasakani/bench-prompts.json").read_text())  # same 4 prompts as the 2026-12-07 run
WIKI = pathlib.Path(a.text).read_text()


def chat(text, max_tokens, temp=0.0):
    """One streamed request. Returns prompt/completion tokens, time to first token, decode rate."""
    body = {"model": a.model, "messages": [{"role": "user", "content": text}], "max_tokens": max_tokens,
            "temperature": temp, "top_p": 1.0, "seed": 0, "stream": True, "stream_options": {"include_usage": True},
            "chat_template_kwargs": json.loads(a.kwargs)}
    if "reasoning_effort" not in body["chat_template_kwargs"]:
        body["reasoning_effort"] = "none"  # Qwen-style models; Inkling takes its effort from the kwargs
    req = urllib.request.Request(a.host + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": "Bearer " + a.key})
    t0 = time.perf_counter(); t_first = t_last = None; usage = {}; chunks = 0; text_out = []
    with urllib.request.urlopen(req, timeout=3600) as r:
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
                    now = time.perf_counter()
                    t_first = t_first or now; t_last = now; chunks += 1; text_out.append(piece)
    n = usage.get("completion_tokens") or chunks
    dec = (n - 1) / (t_last - t_first) if t_first and t_last and t_last > t_first and n > 1 else None
    return dict(prompt_tokens=usage.get("prompt_tokens"), completion_tokens=n, ttft=(t_first or time.perf_counter()) - t0,
                decode_tps=dec, wall=time.perf_counter() - t0, text="".join(text_out))


def long_prompt(n_tok):
    # ~4 characters per token for wikitext; the server reports the exact count
    start = random.randrange(0, len(WIKI) - n_tok * 4 - 1)
    return f"[{random.getrandbits(64):x}] Read the text, then summarise it in one paragraph.\n\n" + WIKI[start:start + n_tok * 4]


out = {"host": a.host, "model": a.model}
tests = a.tests.split(",")
chat("Say hi.", 8)  # warm-up

if "decode" in tests:
    rows = []
    for run in range(a.runs):
        for p in PROMPTS:
            r = chat(p["prompt"], 512); t = r.pop("text"); r["name"] = p["name"]; rows.append(r)
            if run == 0:
                out.setdefault("samples", {})[p["name"]] = t[:600]
            print(f"decode  {p['name']:8s} run {run}  {r['completion_tokens']:4d} tok  {r['decode_tps']:6.1f} tok/s", flush=True)
    tot_tok = sum(r["completion_tokens"] - 1 for r in rows)
    tot_t = sum((r["completion_tokens"] - 1) / r["decode_tps"] for r in rows)
    out["decode"] = dict(rows=rows, tps=tot_tok / tot_t)
    print(f"== decode: {tot_tok / tot_t:.1f} tok/s over {len(rows)} requests (token-weighted)", flush=True)

if "prefill" in tests or "depth" in tests:
    out["prefill"], out["depth"] = [], []
    for d in map(int, a.depths.split(",")):
        if "prefill" in tests:
            r = chat(long_prompt(d), 1); r.pop("text")
            r["prefill_tps"] = r["prompt_tokens"] / r["ttft"] if r["prompt_tokens"] else None
            out["prefill"].append(r)
            print(f"prefill {r['prompt_tokens']:6d} tok  ttft {r['ttft']:6.2f} s  {r['prefill_tps']:8.0f} tok/s", flush=True)
        if "depth" in tests:
            r = chat(long_prompt(d), 256); r.pop("text"); out["depth"].append(r)
            print(f"depth   {r['prompt_tokens']:6d} tok  {r['completion_tokens']:4d} out  {r['decode_tps']:6.1f} tok/s", flush=True)

if "conc" in tests:
    out["conc"] = []
    for c in map(int, a.conc.split(",")):
        res = [None] * c
        def job(i):
            res[i] = chat(PROMPTS[i % len(PROMPTS)]["prompt"], 512)
        t0 = time.perf_counter()
        th = [threading.Thread(target=job, args=(i,)) for i in range(c)]
        [t.start() for t in th]; [t.join() for t in th]
        wall = time.perf_counter() - t0
        tok = sum(r["completion_tokens"] for r in res)
        out["conc"].append(dict(streams=c, tokens=tok, wall=wall, aggregate_tps=tok / wall,
                                per_stream_tps=statistics.mean(r["decode_tps"] for r in res)))
        print(f"conc    {c} streams  {tok:5d} tok in {wall:6.2f} s  aggregate {tok / wall:6.1f} tok/s  "
              f"per stream {out['conc'][-1]['per_stream_tps']:6.1f}", flush=True)

if a.json:
    pathlib.Path(a.json).write_text(json.dumps(out, indent=1))
