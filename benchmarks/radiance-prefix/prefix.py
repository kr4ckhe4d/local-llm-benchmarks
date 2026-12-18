#!/usr/bin/env python3
"""Does a conversation pushed out of VRAM come back from RAM? (Radiance prefix-cache-mib, 2026-12-18.)

Sends four long prompts through an OpenAI-compatible server, thinking off, 16 tokens each:
  A, B, C (different wikitext haystacks of about --size tokens, enough together to push A out of the VRAM KV pool),
  then A again with a different question at the end (a returning conversation).
Prints each time to first token. With no host tier A' is prefilled again (about as slow as A); with one it is
restored from pinned RAM. A final A'' right after A' shows the VRAM hit for reference.

  prefix.py --host http://127.0.0.1:8090 --model qwen4-35B-A3B-radiance-iq6r-128k --size 100000 --json out.json
"""
import argparse, json, pathlib, random, time, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--host", required=True)
ap.add_argument("--model", required=True)
ap.add_argument("--size", type=int, default=100000)
ap.add_argument("--count", type=int, default=3, help="distinct haystacks sent before A returns")
ap.add_argument("--text", default=str(pathlib.Path.home() / "llama.cpp/kld/wikitext-2-raw/wiki.train.raw"))
ap.add_argument("--json")
a = ap.parse_args()
WIKI = pathlib.Path(a.text).read_text()


def chat(text, max_tokens=16):
    body = {"model": a.model, "messages": [{"role": "user", "content": text}], "max_tokens": max_tokens,
            "temperature": 0.0, "seed": 0, "stream": True, "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"enable_thinking": False}, "reasoning_effort": "none"}
    req = urllib.request.Request(a.host + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": "Bearer none"})
    t0 = time.perf_counter(); t_first = None; usage = {}
    with urllib.request.urlopen(req, timeout=7200) as r:
        for line in r:
            line = line.strip()
            if not line.startswith(b"data:") or line[5:].strip() == b"[DONE]":
                continue
            ev = json.loads(line[5:])
            usage = ev.get("usage") or usage
            for ch in ev.get("choices") or []:
                d = ch.get("delta") or {}
                if (d.get("content") or d.get("reasoning_content")) and t_first is None:
                    t_first = time.perf_counter()
    return dict(prompt_tokens=usage.get("prompt_tokens"), ttft=(t_first or time.perf_counter()) - t0,
                cached=(usage.get("prompt_tokens_details") or {}).get("cached_tokens"))


rng = random.Random(1)
cal = chat("Repeat the word ok.\n\n" + WIKI[:40000], 1)
cpt = 40000 / cal["prompt_tokens"]
docs = []
for i in range(a.count):
    s = rng.randrange(0, len(WIKI) - int(a.size * cpt) - 1)
    docs.append(f"[{rng.getrandbits(64):x}] A long document.\n\n" + WIKI[s:s + int((a.size - 200) * cpt)])
steps = [(chr(65 + i), docs[i] + "\n\nIn one sentence, what is the document above about?") for i in range(a.count)]
steps += [("A'", docs[0] + "\n\nName one person mentioned in the document above."),
          ("A''", docs[0] + "\n\nName one place mentioned in the document above.")]
out = {"host": a.host, "model": a.model, "size": a.size, "steps": []}
for name, text in steps:
    r = chat(text)
    print(f"  {name:4s} {r['prompt_tokens']:7d} tok  ttft {r['ttft']:6.2f} s  cached {r['cached']}", flush=True)
    out["steps"].append(dict(name=name, **r))
if a.json:
    pathlib.Path(a.json).write_text(json.dumps(out, indent=1))
