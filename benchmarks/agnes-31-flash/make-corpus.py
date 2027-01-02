#!/usr/bin/env python3
"""Calibration chats (HuggingFaceH4/no_robots, as ../glimmer-uncensored-radiance/make-calib-corpus.py) in Agnes 3.1 Flash's own chat template, thinking off.
None of them is a KLD prompt. uv run --with pyarrow --with jinja2 make-corpus.py PARQUET OUT.jsonl [CHARS]"""
import json, random, re, sys
import jinja2
T = "/mnt/fast/agnes/tokenizer-compat/"
env = jinja2.Environment(trim_blocks=True, lstrip_blocks=True); env.filters["tojson"] = lambda x, **k: json.dumps(x, ensure_ascii=False)
def err(m): raise Exception(m)
env.globals["raise_exception"] = err
tpl = env.from_string(re.sub(r"\{%-?\s*(end)?generation\s*-?%\}", lambda m: "{%- if true -%}" if not m[1] else "{%- endif -%}", open(T + "chat_template.jinja").read()))
def render(msgs, gen): return tpl.render(messages=msgs, add_generation_prompt=gen, enable_thinking=False)
import pyarrow.parquet as pq
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 1_200_000
rows = pq.read_table(sys.argv[1], columns=["messages", "category"]).to_pylist(); random.Random(7).shuffle(rows); n = total = 0
with open(sys.argv[2], "w") as f:
    for r in rows:
        m = [{"role": x["role"], "content": x["content"]} for x in r["messages"]]
        if not m or m[-1]["role"] != "assistant": continue
        t = render(m, False)
        if len(t) > 12000: continue
        f.write(json.dumps({"prompt": t}) + "\n"); n += 1; total += len(t)
        if total >= limit: break
print(n, "documents,", total, "characters")
