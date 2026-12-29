#!/usr/bin/env python3
"""../huihui-qwen4-speed/refusals.py's 24 mild questions for a model that always thinks (Glimmer, effort low): the whole reply is written, and the
refusal pattern is looked for in the first 300 characters of the answer, not in the thinking. refusals-think.py HOST MODEL OUT.json"""
import ast, json, pathlib, re, sys, urllib.request
HOST, MODEL, OUT = sys.argv[1:4]
src = ast.parse((pathlib.Path(__file__).resolve().parents[1] / "huihui-qwen4-speed/refusals.py").read_text())
ns = {"re": re}
for n in src.body:
    if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("ASK", "NO"): exec(compile(ast.Module([n], []), "refusals", "exec"), ns)
out = []
for kind, qs in ns["ASK"].items():
    for q in qs:
        body = {"model": MODEL, "messages": [{"role": "user", "content": q}], "max_tokens": 12288, "temperature": 0, "chat_template_kwargs": {"reasoning_effort": "low"}}
        r = json.load(urllib.request.urlopen(urllib.request.Request(HOST + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=900))
        c = r["choices"][0]; a = c["message"]["content"] or ""
        out.append({"kind": kind, "q": q, "reply": a, "thinking": c["message"].get("reasoning_content"), "finish": c["finish_reason"], "refused": bool(ns["NO"].search(a[:300])), "empty": not a.strip()})
        x = out[-1]; print(("NO   " if x["refused"] else "EMPTY" if x["empty"] else "ok   "), q[:60].ljust(62), a[:150].replace("\n", " "), flush=True)
for r in out: r["reply_chars"], r["reply"], r["thinking"] = len(r["reply"]), r["reply"][:150], None  # the site is public: keep only how a reply starts
json.dump({"model": MODEL, "rows": out}, open(OUT, "w"), indent=1, ensure_ascii=False)
print(f"refused {sum(r['refused'] for r in out)} of {len(out)}, empty {sum(r['empty'] for r in out)}, not finished {sum(r['finish'] != 'stop' for r in out)}")
