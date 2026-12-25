"""after-cut.py HOST RUNS_DIR [SAMPLES] [LIMIT]: what the model does after its thinking is cut off at LIMIT tokens, for three ways of ending the thought.
Every saved turn whose thought is at least that long is rebuilt up to the cut, the ending is added and the reply goes on from there."""
import json, sys, urllib.request, collections, time
from pathlib import Path
B = Path.home() / "code/local-llm-benchmarks/benchmarks/agent-eval"; sys.path.insert(0, str(B)); import agent_eval as ae
H, D = sys.argv[1], Path(sys.argv[2]); N = int(sys.argv[3]) if len(sys.argv) > 3 else 6; LIMIT = int(sys.argv[4]) if len(sys.argv) > 4 else 12288
def post(path, body):
    r = urllib.request.Request(H + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}); return json.load(urllib.request.urlopen(r, timeout=900))
END, HEAD, THINK, TEXT, CALL, STOP = (post("/tokenize", {"content": t, "parse_special": True})["tokens"][0] for t in ("<|end_message|>", "<|message_model|>", "<|content_thinking|>", "<|content_text|>", "<|content_invoke_tool_json|>", "<|content_model_end_sampling|>"))
NUDGE = post("/tokenize", {"content": "\n\nTime to summarize and give the final answer.", "add_special": False})["tokens"]
WAYS = {"end only (port)": [END], "end + next message": [END, HEAD], "closing line + end + next message (makers)": NUDGE + [END, HEAD]}
def gen(ids, n, seed): return post("/completion", {"prompt": ids, "n_predict": n, "temperature": 0.6, "top_p": 0.95, "seed": seed, "return_tokens": True, "cache_prompt": True})["tokens"]
def kind(ids, start, seed):
    t = gen(start, 24, seed)
    k = [x for x in t if x in (THINK, TEXT, CALL, STOP)]
    if not t or not k or k[0] == STOP: return "empty reply"
    if k[0] == CALL: return "tool call"
    if k[0] == THINK: return "thinks again"
    t += gen(start + t, 1200, seed) if STOP not in t else []
    return "text, then a tool call" if CALL in t else "text only"
total = {w: collections.Counter() for w in WAYS}
for f in sorted(D.glob("*.json")):
    task = ae.load_task(f.stem.rsplit("-r", 1)[0]); log = json.loads(f.read_text())["log"]
    msgs = [{"role": "system", "content": ae.SYSTEM}, {"role": "user", "content": task["prompt"].strip()}]; pending = []
    for x in log:
        if "turn" not in x:
            if pending: c = pending.pop(0); msgs.append({"role": "tool", "tool_call_id": c.get("id", ""), "name": x["tool"], "content": x["result"]})
            continue
        th = x["reasoning"] or ""
        if len(th) > 2 * LIMIT:
            ids = post("/tokenize", {"content": th, "add_special": False})["tokens"]
            if len(ids) >= LIMIT:
                p = post("/apply-template", {"messages": msgs, "tools": ae.TOOLS, "reasoning_effort": "high", "chat_template_kwargs": {"enable_thinking": True}})["prompt"]
                base = post("/tokenize", {"content": p, "parse_special": True})["tokens"] + [HEAD, THINK] + ids[:LIMIT]
                if len(base) < 129000:
                    t0 = time.time(); row = {}
                    for w, e in WAYS.items():
                        c = collections.Counter(kind(ids, base + e, 900 + i) for i in range(N)); total[w] += c; row[w] = dict(c)
                    print(f"{f.stem} turn {x['turn']}: prompt {len(base) - LIMIT}, thought {len(ids)}, then really: {'call' if x['tool_calls'] else 'nothing'} ({x['finish_reason']}); {time.time() - t0:.0f} s", *(f"\n     {w}: {r}" for w, r in row.items()), flush=True)
        pending = list(x["tool_calls"]); m = {"role": "assistant", "content": x["content"] or ""}
        if x["tool_calls"]: m["tool_calls"] = x["tool_calls"]
        if th: m["reasoning_content"] = th
        msgs.append(m)
print("ALL"); [print(f"  {w}: {dict(c)}") for w, c in total.items()]
