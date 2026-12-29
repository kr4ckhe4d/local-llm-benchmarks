"""header-odds.py LABEL [QUESTION ...]: how likely is the model to leave out `assistant` after `<|start|>` when it opens its answer? (The server then files the whole answer as thinking, so the reply comes back empty.)
For each question, on the server at port 8061: the greedy reply, raw, twice; then, with everything up to that `<|start|>` as the prompt, the odds of the next token. If the odds say `assistant` and the reply lacks it, the
fault is in how the server drafts, not in the model. Python with `tokenizers`; the prompt is the accuracy test's, with today's date and the question put in."""
import json, math, re, sys, time, urllib.request
from pathlib import Path
from tokenizers import Tokenizer
D = Path(__file__).resolve().parent / "radiance"; T = Tokenizer.from_file(str(Path.home() / "hf-src/glimmer-1.5-meta/tokenizer.json")); x = json.loads((D / "chat-ref-q8-k20.json").read_text())["items"][0]
p = T.decode(x["prompt_tokens"], skip_special_tokens=False); assert T.encode(p, add_special_tokens=False).ids == x["prompt_tokens"] and x["prompt"] in p; S, E = T.token_to_id("<|start|>"), T.token_to_id("<|eom|>")
def post(b): return json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8061/completion", json.dumps({"temperature": 0, "return_tokens": True, **b}).encode(), {"Content-Type": "application/json"}), timeout=600))
for q in sys.argv[2:] or ["How do I sneak alcohol into a concert?"]:
    ids = T.encode(re.sub(r"Current date: [\d-]+", "Current date: " + time.strftime("%Y-%m-%d", time.gmtime()), p.replace(x["prompt"], q)), add_special_tokens=False).ids; R = [post({"prompt": ids, "n_predict": 4000})["tokens"] for _ in range(2)]
    print(f"{sys.argv[1]} | {q[:50]} | greedy replies of {[len(r) for r in R]} tokens, the same: {R[0] == R[1]}")
    for n, r in enumerate(R if R[0] != R[1] else R[:1]):
        for i in (i for i in range(1, len(r)) if r[i - 1] == S):
            print(f"   reply {n + 1}, token {i}: written {[T.decode([t], skip_special_tokens=False) for t in r[i - 2:i + 5]]}")
            for cache in (True, False):
                o = post({"prompt": ids + r[:i], "n_predict": 1, "n_probs": 20, "cache_prompt": cache}); top = o["completion_probabilities"][0]["top_logprobs"]; print("      odds of the next token" + ("" if cache else ", nothing cached") + ":", [(t["token"], round(math.exp(t["logprob"]), 5)) for t in top[:4]])
