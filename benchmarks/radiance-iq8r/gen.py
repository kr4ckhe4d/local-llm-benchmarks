import json, sys, urllib.request
R = json.load(open(sys.argv[1])); bad = 0; tot = 0; refbad = 0; out = []
for n, it in enumerate(R["items"]):
    b = {"prompt": it["prompt_tokens"], "n_predict": 160, "temperature": 0, "cache_prompt": False, "return_tokens": True}
    r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8060/completion", json.dumps(b).encode(),
        {"Content-Type": "application/json"}), timeout=300))
    t = r["tokens"]; z = t.count(0); bad += z; tot += len(t); refbad += it["answer"].count(0)
    out.append({"n": n, "tokens": t, "content": r.get("content", "")})
    if z: print(f"prompt {n}: {z} x token 0 in {len(t)}: {r.get('content','')[:160]!r}")
print(f"token 0 in IQ8R answers: {bad} of {tot}; in the BF16 reference answers: {refbad}")
json.dump(out, open(sys.argv[2], "w"))
