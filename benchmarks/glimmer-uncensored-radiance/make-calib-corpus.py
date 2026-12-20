#!/usr/bin/env python3
"""Calibration corpus for rad --calib-corpus: chats from HuggingFaceH4/no_robots (train_sft), rendered
with Meta's Muse Glimmer 1.5 chat template (prompt + the human-written answer), one {"prompt"} a line.
Kept apart from the KLD corpus (benchmarks/chat-kld), so calibration never sees the evaluation text.
usage: make-calib-corpus.py PARQUET TEMPLATE OUT.jsonl [--chars N] [--seed S]"""
import argparse, json, random
import jinja2
import pyarrow.parquet as pq

ap = argparse.ArgumentParser()
ap.add_argument("parquet"); ap.add_argument("template"); ap.add_argument("out")
ap.add_argument("--chars", type=int, default=200_000, help="total characters (~4 per token)")
ap.add_argument("--max-doc-chars", type=int, default=12_000)
ap.add_argument("--seed", type=int, default=1)
a = ap.parse_args()

env = jinja2.Environment(trim_blocks=True, lstrip_blocks=True)
env.globals["raise_exception"] = lambda m: (_ for _ in ()).throw(Exception(m))
src = open(a.template).read()
for t in ("{% generation %}", "{% endgeneration %}", "{%- generation %}", "{%- endgeneration %}", "{% generation -%}", "{% endgeneration -%}"):
    src = src.replace(t, "")  # HF training-mask markers, not Jinja
tpl = env.from_string(src)

rows = pq.read_table(a.parquet, columns=["messages", "category"]).to_pylist()
random.Random(a.seed).shuffle(rows)
total, n, cats = 0, 0, {}
with open(a.out, "w") as f:
    for r in rows:
        msgs = [{"role": m["role"], "content": m["content"]} for m in r["messages"]]
        if not msgs or msgs[-1]["role"] != "assistant":
            continue
        text = tpl.render(messages=msgs, add_generation_prompt=False, bos_token="")
        if len(text) > a.max_doc_chars:
            continue
        f.write(json.dumps({"prompt": text}) + "\n")
        total += len(text); n += 1; cats[r["category"]] = cats.get(r["category"], 0) + 1
        if total >= a.chars:
            break
print(f"{n} documents, {total} chars (~{total // 4} tokens): {cats}")
