"""headers.py sample PORT LABEL [N] | score PORT LABEL PREFIXES.json: how often does a model leave out `assistant` in the header of its answer (`<|start|> to=user` for `<|start|>assistant to=user`)? Radiance then files the
answer as thinking and the reply comes back empty.
sample: the 32 prompts of the accuracy test and the 24 of refusals-think.py, thinking level low, first turn; one greedy and N sampled thinkings each (default 8; temperature 1, top-p 0.95, top-k 64), four at once, cut
after the answer's `<|start|>`, saved to OUT (default the temp folder) as header-prefixes-LABEL.json, then scored. score: the odds of the next token after each saved text, on any server (FORCE_TEMP=-1 for llama.cpp). Python with `tokenizers`."""
import ast, json, math, os, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tokenizers import Tokenizer
H = Path(__file__).resolve().parent; D = H / "radiance"; T = Tokenizer.from_file(str(Path.home() / "hf-src/glimmer-1.5-meta/tokenizer.json")); S, A = T.token_to_id("<|start|>"), T.encode("assistant", add_special_tokens=False).ids[0]; PORT, LAB = sys.argv[2:4]
def post(b): return json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}/completion", json.dumps({"return_tokens": True, "cache_prompt": True, **b}).encode(), {"Content-Type": "application/json"}), timeout=900))
if sys.argv[1] == "sample":
    N = int(sys.argv[4]) if len(sys.argv) > 4 else 8; I = json.loads((D / "chat-ref-q8-k20.json").read_text())["items"]; p = T.decode(I[0]["prompt_tokens"], skip_special_tokens=False); today = "Current date: " + time.strftime("%Y-%m-%d", time.gmtime())
    ask = next(ast.literal_eval(n.value) for n in ast.parse((H.parent / "huihui-qwen4-speed/refusals.py").read_text()).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "ASK")
    qs = [("accuracy", x["prompt"]) for x in I] + [("questions", q) for v in ask.values() for q in v]
    def one(a):
        (kind, q), i = a; t = T.encode(re.sub(r"Current date: [\d-]+", today, p.replace(I[0]["prompt"], q)), add_special_tokens=False).ids
        r = post({"prompt": t, "n_predict": 3000, "stop": ["<|start|>"], **({"temperature": 0} if i == 0 else {"temperature": 1.0, "top_p": 0.95, "top_k": 64})})["tokens"]
        r = r[:r.index(S) + 1] if S in r else r + [S] if T.id_to_token(r[-1]) == "<|eom|>" else None; return {"kind": kind, "q": q[:80], "greedy": i == 0, "tokens": t + r} if r else {"kind": kind, "q": q[:80], "greedy": i == 0, "tokens": None}
    with ThreadPoolExecutor(4) as e: X = list(e.map(one, [(q, i) for i in range(N + 1) for q in qs]))
    F = Path(os.environ.get("OUT", "/tmp")) / f"header-prefixes-{LAB.replace(' ', '-').replace(',', '')}.json"; F.write_text(json.dumps(X))
else: F = Path(sys.argv[4]); X = json.loads(F.read_text())
def odds(x):
    if not x["tokens"]: return None
    top = post({"prompt": x["tokens"], "n_predict": 1, "n_probs": 20, "temperature": float(os.environ.get("FORCE_TEMP", 0))})["completion_probabilities"][0]["top_logprobs"]; return 1 - sum(math.exp(t["logprob"]) for t in top if t["id"] == A)
with ThreadPoolExecutor(int(os.environ.get("AT_ONCE", 4))) as e: O = list(e.map(odds, X))
R = [(x, o) for x, o in zip(X, O) if o is not None]
def line(name, rows, served):
    v = [(o if o >= 0.05 else 0.0) if served else o for _, o in rows]; n = len(v); m = sum(v) / n; se = (sum((a - m) ** 2 for a in v) / max(1, n - 1) / n) ** .5
    print(f"  {name}: {n} replies, word left out in {100 * m:.3f}% +/- {100 * se:.3f}" + (" as sampled (top-p 0.95)" if served else " by the model's own odds") + f"; above 1%: {sum(o > .01 for _, o in rows)}, above 50%: {sum(o > .5 for _, o in rows)}, highest {100 * max(o for _, o in rows):.1f}%", flush=True)
print(f"{LAB} on {F.name}: {len(X) - len(R)} replies without an answer header")
line("sampled", [r for r in R if not r[0]["greedy"]], False); line("sampled", [r for r in R if not r[0]["greedy"]], True); line("greedy", [r for r in R if r[0]["greedy"]], False)
for x, o in sorted(R, key=lambda r: -r[1])[:5]: print(f"     {100 * o:5.1f}% {'greedy ' if x['greedy'] else 'sampled'} {x['q'][:70]!r} after {T.decode(x['tokens'][-14:-2], skip_special_tokens=False)!r}")
with (D / "headers.jsonl").open("a") as h: h.write(json.dumps({"label": LAB, "file": F.name, "odds": [None if o is None else round(o, 6) for o in O]}) + "\n")
