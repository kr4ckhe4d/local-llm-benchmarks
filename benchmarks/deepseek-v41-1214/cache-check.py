"""Multi-turn prefix resume: a ~20K-token conversation grows by a turn at a time; prints ttft, cached tokens and recall."""
import json, sys, time, urllib.request, random
H, M = sys.argv[1], sys.argv[2]; random.seed(7)
W = "river stone lamp orbit velvet cargo maple signal harbor copper".split()
def text(n): return " ".join(random.choice(W) + str(random.randrange(1000)) for _ in range(n))
msgs = [{"role": "system", "content": "Answer briefly."},
        {"role": "user", "content": text(2500) + "\nThe vault code is 7315.\n" + text(2500) + "\nReply with OK."}]
ok = True
for turn in range(5):
    body = {"model": M, "messages": msgs, "stream": True, "stream_options": {"include_usage": True}, "max_tokens": 60, "temperature": 0,
            "chat_template_kwargs": {"enable_thinking": False}}
    t = time.time(); first = None; out = ""; use = {}
    with urllib.request.urlopen(urllib.request.Request(H + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=300) as r:
        for l in r:
            if not l.startswith(b"data: ") or b"[DONE]" in l: continue
            d = json.loads(l[6:]); use = d.get("usage") or use
            c = (d["choices"][0]["delta"].get("content") if d.get("choices") else None)
            if c: first = first or time.time() - t; out += c
    print(f"turn {turn}: prompt {use.get('prompt_tokens')} cached {(use.get('prompt_tokens_details') or {}).get('cached_tokens')} ttft {first:.2f}s reply {out[:50]!r}", flush=True)
    if turn: ok &= want in out
    want = "7315" if turn % 2 == 0 else str(1000 + turn)
    msgs += [{"role": "assistant", "content": out},
             {"role": "user", "content": text(150) + (f"\nWhat is the vault code? Digits only." if turn % 2 == 0 else f"\nThe door code is {1000+turn}. What is the door code? Digits only.")}]
print("RECALL", "ok" if ok else "WRONG"); sys.exit(not ok)
