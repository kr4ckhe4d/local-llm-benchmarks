#!/usr/bin/env python3
"""name-odds.py make PORT | score PORT LABEL: how likely is a model to call `bash.exec` where it should call `bash`? Takes the saved first turns of the coding runs of both uncensored Glimmers
(thinking and preamble as written), cuts them right after `<atem:invoke name="bash` (the channel header before it is always right), and reads the odds of the next token: `">` ends the right name, one starting with a dot makes it the invented one.
make: renders and tokenises them on a llama-server (its template file must be the one Radiance serves) into name-odds-prompts.json; score: asks the server on PORT, FORCE_TEMP -1 for llama.cpp, 0 for Radiance."""
import json, math, os, sys, urllib.request
from pathlib import Path
D = Path(__file__).resolve().parent; sys.path.insert(0, str(D.parent / "agent-eval")); import agent_eval as ae
PORT = sys.argv[2]; F = D / os.environ.get("PROMPTS", "radiance/name-odds-prompts.json"); OUT = D / "radiance/name-odds.jsonl"
def post(path, b): return json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=600))
if sys.argv[1] == "make":
    items = []
    for lab in ("huihui-glimmer-1.5-iq4r-meta-template-think", "glimmer-1.5-uncensored-iq4r-think"):
        for f in sorted((D.parent / "agent-eval/results" / lab / "runs").glob("*.json")):
            d = json.loads(f.read_text()); e = d["log"][0]; c = (e.get("tool_calls") or [None])[0]
            if not c or not c["function"]["name"].startswith("bash"): continue
            call = {"id": "call_1", "type": "function", "function": {"name": "bash", "arguments": c["function"]["arguments"]}}
            msgs = [{"role": "system", "content": ae.SYSTEM}, {"role": "user", "content": ae.load_task(d["metrics"]["task"])["prompt"].strip()},
                    {"role": "assistant", "content": e.get("content") or "", "reasoning_content": e.get("reasoning") or "", "tool_calls": [call]}, {"role": "tool", "tool_call_id": "call_1", "content": "ok"}]
            t = post("/apply-template", {"messages": msgs, "tools": ae.TOOLS, "chat_template_kwargs": {"reasoning_effort": "xhigh"}})["prompt"]
            cut = '<atem:invoke name="bash'; i = t.rfind(cut); assert i > 0 and t[i + len(cut):].startswith('">') and "assistant to=bash<|message|>" in t[i - 80:i], t[-600:]
            t = t[:i + len(cut)]; items.append({"run": f"{lab}/{f.stem}", "tokens": post("/tokenize", {"content": t, "add_special": True, "parse_special": True})["tokens"], "end": t[-160:]})
    F.write_text(json.dumps(items)); print(len(items), "prompts;", items[0]["end"]); sys.exit()
rows = []
for x in json.loads(F.read_text()):
    r = post("/completion", {"prompt": x["tokens"], "n_predict": 1, "temperature": float(os.environ.get("FORCE_TEMP", -1)), "n_probs": 20, "cache_prompt": True, "return_tokens": True})
    top = r["completion_probabilities"][0]["top_logprobs"]; rows.append({"run": x["run"], "dot": sum(math.exp(t["logprob"]) for t in top if t["token"].startswith(".")), "top": [(t["token"], round(math.exp(t["logprob"]), 4)) for t in top[:3]]})
d = [r["dot"] for r in rows]; n = len(d); m = sum(d) / n; se = (sum((v - m) ** 2 for v in d) / (n - 1) / n) ** .5
print(f"{sys.argv[3]:44} odds of an invented name: {100 * m:5.2f}% +/- {100 * se:.2f} over {n} openings, median {100 * sorted(d)[n // 2]:.2f}%, highest {100 * max(d):.0f}%", flush=True)
with OUT.open("a") as h: h.write(json.dumps({"label": sys.argv[3], "mean": m, "se": se, "rows": rows}) + "\n")
