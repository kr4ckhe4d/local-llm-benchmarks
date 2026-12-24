#!/usr/bin/env python3
"""very-deep.py HOST MODEL OUT.json [TOKENS]: writing speed near the end of the 256K window with the preset's own sampling (needle.py's summaries are one greedy reply each).
The same ~237K tokens of wikitext and six questions about them, 500 tokens a reply; the text is read once and then comes from the cache."""
import json, sys, time, urllib.request
from pathlib import Path

HOST, MODEL, OUT = sys.argv[1:4]; N = int(sys.argv[4]) if len(sys.argv) > 4 else 237000; WIKI = (Path.home() / "llama.cpp/kld/wikitext-2-raw/wiki.train.raw").read_text(); T = WIKI[1_000_000:1_000_000 + int(N * 4.33)]
ASK = ["Summarise the document in about 400 words.", "List fifteen people named in the document and say who each of them is.", "Write a quiz of twelve questions about the document, with the answers.",
       "Pick one article in the document and explain it to a ten-year-old.", "Which of the articles are about sport? Describe each of them in two sentences.", "Write a short story that uses three places named in the document."]
rows = []
for q in ASK:
    b = {"model": MODEL, "messages": [{"role": "user", "content": f"The following is a long document.\n\n{T}\n\n---\n\n{q}"}], "max_tokens": 500, "reasoning_effort": "none", "stream": True, "stream_options": {"include_usage": True}}
    t0 = time.perf_counter(); first = last = None; u = {}
    with urllib.request.urlopen(urllib.request.Request(HOST + "/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=900) as r:
        for line in r:
            if not line.startswith(b"data:") or line[5:].strip() == b"[DONE]": continue
            e = json.loads(line[5:]); u = e.get("usage") or u
            for c in e.get("choices") or []:
                d = c.get("delta") or {}
                if d.get("content") or d.get("reasoning_content") or d.get("reasoning"): last = time.perf_counter(); first = first or last
    rows.append({"prompt": u["prompt_tokens"], "gen": u["completion_tokens"], "ttft": first - t0, "decode": last - first}); x = rows[-1]
    print(f"  {x['prompt']} tokens deep: first token {x['ttft']:.2f} s, {x['gen']} tokens at {(x['gen'] - 1) / x['decode']:.1f} tok/s", flush=True)
g, s = sum(x["gen"] - 1 for x in rows), sum(x["decode"] for x in rows); print(f"together {g / s:.1f} tok/s over {g} tokens"); json.dump({"model": MODEL, "rows": rows, "tok_s": g / s}, open(OUT, "w"), indent=1)
