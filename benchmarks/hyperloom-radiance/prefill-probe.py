import json, pathlib, random, sys, time, urllib.request
P = sys.argv[1]; MODEL = sys.argv[2] if len(sys.argv) > 2 else 'qwen4-iq6r'; S = pathlib.Path.home() / "code/local-llm-benchmarks/benchmarks/hyperloom-radiance/scripts"
notes = " ".join(i["prompt"] for i in json.loads((S / "chat-ref-bf16.json").read_text())["items"])
wiki = (pathlib.Path.home() / "llama.cpp/kld/wikitext-2-raw/wiki.test.raw").read_text()
def ttft(text):
    body = {"model": MODEL, "messages": [{"role": "user", "content": text}], "max_tokens": 1, "temperature": 0,
            "stream": True, "stream_options": {"include_usage": True}, "chat_template_kwargs": {"enable_thinking": False},
            "reasoning_effort": "none"}
    req = urllib.request.Request(f"http://127.0.0.1:{P}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.perf_counter(); first = None; n = 0
    with urllib.request.urlopen(req, timeout=600) as r:
        for line in r:
            if line.startswith(b"data:") and line[5:].strip() != b"[DONE]":
                ev = json.loads(line[5:]); first = first or (time.perf_counter() if ev.get("choices") else None)
                n = (ev.get("usage") or {}).get("prompt_tokens") or n
    return n, n / ((first or time.perf_counter()) - t0)
for name in ("notes", "notes", "wiki", "wiki"):
    nonce = f"[{random.getrandbits(64):x}] "
    if name == "notes":
        text = nonce + "Summarise the following notes in one paragraph.\n\n" + (notes + "\n") * 14
    else:
        s = random.randrange(0, len(wiki) - 32000); text = nonce + "Read the text, then summarise it in one paragraph.\n\n" + wiki[s:s + 32000]
    n, tps = ttft(text); print(f"   prefill {name:5s} {n:5d} tok  {tps:6.0f} tok/s", flush=True)
