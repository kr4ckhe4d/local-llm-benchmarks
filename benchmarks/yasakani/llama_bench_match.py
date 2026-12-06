#!/usr/bin/env python3
"""Run YASAKANI's `bench` prompts against a llama.cpp server with the same settings
(greedy, thinking off, ignore_eos, fixed token count) so the tok/s numbers compare.

usage: llama_bench_match.py --model <router preset> [--host URL] [--n 512] [--runs 2] [--json out.json]
"""
import argparse, json, pathlib, statistics, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--host", default="http://127.0.0.1:8090")
ap.add_argument("--model", required=True)
ap.add_argument("--n", type=int, default=512)
ap.add_argument("--runs", type=int, default=2)
ap.add_argument("--prompts", default=str(pathlib.Path(__file__).with_name("bench-prompts.json")))
ap.add_argument("--json")
# --temp > 0 samples like the Qwen4 preset (top-p 0.95, top-k 20, min-p 0), a fixed seed per request
ap.add_argument("--temp", type=float, default=0.0)
a = ap.parse_args()

prompts = json.load(open(a.prompts))
rows = []
# one warm-up request so the model load is not timed
def ask(text, seed=0):
    body = {"model": a.model, "messages": [{"role": "user", "content": text}], "max_tokens": a.n,
            "temperature": a.temp, "ignore_eos": True, "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False}}
    if a.temp > 0:
        body.update(top_p=0.95, top_k=20, min_p=0.0, seed=seed)
    req = urllib.request.Request(a.host + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=1800))

ask("Say hi.")
for p in prompts:
    for run in range(a.runs):
        r = ask(p["prompt"], seed=1000*run + len(rows))
        t = r.get("timings", {})
        row = dict(test=p["name"], run=run + 1, prompt_tokens=t.get("prompt_n"), tokens=t.get("predicted_n"),
                   seconds=round(t.get("predicted_ms", 0) / 1000, 3), tokens_per_s=round(t.get("predicted_per_second", 0), 1),
                   draft_n=t.get("draft_n"), draft_accepted=t.get("draft_n_accepted"))
        rows.append(row)
        print("%-12s run %d  prompt %5s  generated %5s  %7.1f tokens/s  draft %s/%s" % (
            row["test"], row["run"], row["prompt_tokens"], row["tokens"], row["tokens_per_s"],
            row["draft_accepted"], row["draft_n"]), flush=True)
mean = statistics.mean(r["tokens_per_s"] for r in rows)
acc = sum(r["draft_accepted"] or 0 for r in rows); drafted = sum(r["draft_n"] or 0 for r in rows)
print("mean over %d run(s): %.1f tokens/s   (%s, %s, thinking off, %d tokens each)%s" % (
    len(rows), mean, a.model, "greedy" if a.temp == 0 else "temp %.2g" % a.temp, a.n,
    "   drafts %d/%d (%.1f%%)" % (acc, drafted, 100*acc/drafted) if drafted else ""))
if a.json:
    json.dump(dict(model=a.model, host=a.host, tokens_per_test=a.n, runs=rows, mean_tokens_per_s=round(mean, 1)),
              open(a.json, "w"), indent=1)
