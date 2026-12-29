#!/usr/bin/env python3
"""tool-names.py MODEL OUT.json [N] [EFFORT ...]: how often does a model call a tool that does not exist? Sends the opening request of all 21 agent-eval tasks (its system prompt, its five tools,
the bug report) N times at each effort (default 10; xhigh low), four at once, with the preset's own sampling, and counts the names called that are not in the list. Nothing is run.
HOST from the environment (default the router)."""
import collections, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent-eval"))
import agent_eval as ae
HOST = os.environ.get("HOST", "http://127.0.0.1:8090"); model, out = sys.argv[1:3]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 10; efforts = sys.argv[4:] or ["xhigh", "low"]
KNOWN = {t["function"]["name"] for t in ae.TOOLS}; T = {t: ae.load_task(t)["prompt"].strip() for t in ae.all_tasks()}

def one(job):
    eff, task, rep = job
    b = {"model": model, "messages": [{"role": "system", "content": ae.SYSTEM}, {"role": "user", "content": T[task]}], "tools": ae.TOOLS, "tool_choice": "auto", "max_tokens": 8192, "reasoning_effort": eff}
    r = json.load(urllib.request.urlopen(urllib.request.Request(HOST + "/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=900)); c = r["choices"][0]; m = c["message"]
    return {"effort": eff, "task": task, "rep": rep, "finish": c["finish_reason"], "tokens": r["usage"]["completion_tokens"], "names": [x["function"]["name"] for x in m.get("tool_calls") or []]}

jobs = [(e, t, r) for e in efforts for r in range(N) for t in T]; one((efforts[0], next(iter(T)), 0)); t0 = time.time()   # the first request loads the model
with ThreadPoolExecutor(4) as p: rows = list(p.map(one, jobs))
json.dump({"model": model, "tools": sorted(KNOWN), "seconds": round(time.time() - t0), "rows": rows}, open(out, "w"))
for e in efforts:
    R = [r for r in rows if r["effort"] == e]; bad = [r for r in R if set(r["names"]) - KNOWN]
    print(f"{model} {e}: {len(bad)} of {len(R)} first replies call a tool that does not exist {dict(collections.Counter(n for r in bad for n in r['names'] if n not in KNOWN))}, "
          f"{sum(not r['names'] for r in R)} call none, {sum(r['finish'] == 'length' for r in R)} cut off, {sum(r['tokens'] for r in R) / len(R):.0f} tokens each", flush=True)
print(f"{len(rows)} replies in {time.time() - t0:.0f} s")
