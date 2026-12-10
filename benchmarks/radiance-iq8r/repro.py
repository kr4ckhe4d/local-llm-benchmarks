import json, sys, urllib.request
R = json.load(open(sys.argv[1])); it = R["items"][0]; P, A = it["prompt_tokens"], it["answer"]
def q(i, cache):
    b = {"prompt": P + A[:i], "n_predict": 1, "temperature": 0, "n_probs": 5, "cache_prompt": cache, "return_tokens": True}
    r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8060/completion", json.dumps(b).encode(),
        {"Content-Type": "application/json"}), timeout=120))
    t = r["completion_probabilities"][0]["top_logprobs"]
    return [(x["id"], round(x["logprob"], 2)) for x in t[:3]], r.get("tokens")
print("ref at 38:", sorted(it["top"][38].items(), key=lambda x: -x[1])[:2])
for i in range(30, 42): print("seq", i, *q(i, True))
print("cold 38 (other prompt first)"); q(5, False)
print("cold", 38, *q(38, False))
print("cold", 38, "again", *q(38, False))
