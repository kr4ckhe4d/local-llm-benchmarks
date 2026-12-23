"""Does each effort level reach the model? effort.py [LEVEL ...], - for a request naming none; HOST and MODEL from the environment."""
import json, os, sys, urllib.request
P = "A bat and a ball cost $1.10 in total. The bat costs $1.00 more than the ball. A train leaves at 3:40 pm and the trip takes 2 h 35 min; when does it arrive? Answer both briefly."
for eff in [None if x == "-" else x for x in sys.argv[1:]] or (None, "none", "low", "high", "max"):
    b = {"model": os.environ.get("MODEL", "mistral5-nano"), "messages": [{"role": "user", "content": P}], "max_tokens": 12000, "temperature": 0}
    if eff: b["reasoning_effort"] = eff
    r = urllib.request.Request(os.environ.get("HOST", "http://127.0.0.1:8090") + "/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(r, timeout=900))
    m = d["choices"][0]["message"]
    print(f"effort={eff!s:5}  reasoning {d['usage']['completion_tokens_details']['reasoning_tokens']:5} tok  answer {m['content'][:90]!r}")
