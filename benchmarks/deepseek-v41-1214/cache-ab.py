"""Same scripted conversations (history fixed, so both arms see identical prompts); one line per answer. HOST MODEL OUT.json"""
import json, sys, time, urllib.request, random
H, M, O = sys.argv[1:4]
W = "river stone lamp orbit velvet cargo maple signal harbor copper".split()
rows = []
for seed in range(6):
    rnd = random.Random(seed); code = str(rnd.randrange(1000, 9999))
    text = lambda n: " ".join(rnd.choice(W) + str(rnd.randrange(1000)) for _ in range(n))
    msgs = [{"role": "system", "content": "Answer briefly."},
            {"role": "user", "content": text(1800) + f"\nThe vault code is {code}.\n" + text(1200) + "\nReply with OK."}]
    want = "OK"
    for turn in range(6):
        body = {"model": M, "messages": msgs, "max_tokens": 40, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}}
        t = time.time()
        with urllib.request.urlopen(urllib.request.Request(H + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=300) as r: d = json.load(r)
        out = d["choices"][0]["message"]["content"] or ""; u = d["usage"]
        rows.append({"seed": seed, "turn": turn, "ok": want in out, "want": want, "out": out[:90], "s": round(time.time() - t, 2), "prompt": u["prompt_tokens"], "cached": (u.get("prompt_tokens_details") or {}).get("cached_tokens")})
        msgs.append({"role": "assistant", "content": want})
        if turn % 2 == 0: want = code; q = "What is the vault code? Digits only."
        else: want = str(rnd.randrange(1000, 9999)); q = f"The door code is {want}. What is the door code? Digits only."
        msgs.append({"role": "user", "content": text(150) + "\n" + q})
json.dump(rows, open(O, "w"), indent=0)
print(f"AB {sum(r['ok'] for r in rows)}/{len(rows)} right, cached {sum(r['cached'] or 0 for r in rows)}, {sum(r['s'] for r in rows):.0f} s")
for r in rows:
    if not r["ok"]: print("  wrong", {k: r[k] for k in ("seed", "turn", "want", "out", "cached")})
