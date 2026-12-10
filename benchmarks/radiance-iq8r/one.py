# one.py -- the cold failing query only (prompt 0, answer position POS, default 38): for oracle runs.
import json, os, sys, urllib.request
R = json.load(open(sys.argv[1])); it = R["items"][0]; P, A = it["prompt_tokens"], it["answer"]
i = int(os.environ.get("POS", 38))
b = {"prompt": P + A[:i], "n_predict": 1, "temperature": 0, "n_probs": 3, "cache_prompt": False, "return_tokens": True}
r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8060/completion", json.dumps(b).encode(),
    {"Content-Type": "application/json"}), timeout=3600))
print("pos", i, "prompt len", len(P) + i, r["completion_probabilities"][0]["top_logprobs"])
