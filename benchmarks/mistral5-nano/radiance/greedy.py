#!/usr/bin/env python3
"""Greedy replies from a running server, for comparing two placements of the same weights.
  greedy.py PORT OUT.json   (temperature 0, low effort, 384 tokens, four prompts)"""
import json, sys, urllib.request
PROMPTS = ["Explain in one paragraph why the sky is blue.",
           "Write a Python function that returns the n-th Fibonacci number iteratively.",
           "List the first ten prime numbers and their sum.",
           "Translate 'The library opens at nine and closes at five.' into French, German and Japanese."]
out = []
for p in PROMPTS:
    body = {"model": "mistral5", "messages": [{"role": "user", "content": p}], "temperature": 0,
            "max_tokens": 384, "reasoning_effort": "low", "logprobs": True, "top_logprobs": 1}
    r = urllib.request.Request(f"http://127.0.0.1:{sys.argv[1]}/v1/chat/completions", json.dumps(body).encode(),
                               {"Content-Type": "application/json"})
    m = json.load(urllib.request.urlopen(r, timeout=600))["choices"][0]
    lp = [t.get("logprob") for t in ((m.get("logprobs") or {}).get("content") or [])]
    out.append({"prompt": p, "reasoning": m["message"].get("reasoning_content"), "content": m["message"]["content"],
                "logprobs": lp})
    print(f"  {p[:40]!r}: {len(m['message']['content'] or '')} chars")
json.dump(out, open(sys.argv[2], "w"), indent=1)
