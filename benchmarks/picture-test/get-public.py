#!/usr/bin/env python3
"""get-public.py: fetches the public picture questions named in public-rows.json from Hugging Face's dataset viewer into $PICTURES (default /mnt/fast/picture-test) and writes public.json there.
The pictures, questions and answers belong to their datasets, so only the row numbers are kept in this repo. Run with `pick` to draw the rows again (seed 2026): textvqa rows count only
if at least six of its ten people gave the same answer, and "unanswerable" ones are left out."""
import collections, json, os, random, re, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

D = Path(__file__).resolve().parent; O = Path(os.environ.get("PICTURES", "/mnt/fast/picture-test")); (O / "public").mkdir(parents=True, exist_ok=True); N = 60
SETS = {"textvqa": ("lmms-lab-encoder/textvqa", "default", "validation", 5000), "docvqa": ("lmms-lab-encoder/DocVQA", "DocVQA", "validation", 5349), "chartqa": ("HuggingFaceM4/ChartQA", "default", "test", 2500), "realworldqa": ("xai-org/RealworldQA", "default", "test", 765)}


def get(url, tries=7):
    for i in range(tries):
        try: return urllib.request.urlopen(url, timeout=60).read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if i == tries - 1: raise
            time.sleep(3 * (i + 1) if getattr(e, "code", 0) != 429 else 20)


def row(name, n):
    ds, conf, split, _ = SETS[name]; r = json.loads(get("https://datasets-server.huggingface.co/rows?" + urllib.parse.urlencode({"dataset": ds, "config": conf, "split": split, "offset": n, "length": 1})))["rows"][0]["row"]
    q = r.get("question") or r["query"]; a = r["answers"] if "answers" in r else r["label"] if "label" in r else [r["answer"]]; a = [str(x).strip() for x in (a if isinstance(a, list) else [a])]
    if name == "textvqa":
        top, k = collections.Counter(re.sub(r"[^\w ]", "", x.lower()).strip() for x in a).most_common(1)[0]
        if k < 6 or not top or "unanswer" in top or "answering does not" in top: return None
    f = O / "public" / f"{name}-{n}{'.png' if '.png' in r['image']['src'].split('?')[0] else '.jpg'}"
    if not f.exists(): f.write_bytes(get(r["image"]["src"]))
    return {"id": f"{name}-{n}", "set": name, "pic": f"public/{f.name}", "q": q, "a": a}


rows = D / "public-rows.json"; pick = "pick" in sys.argv
want = {k: random.Random(f"2026-{k}").sample(range(v[3]), N * 2 if k == "textvqa" else N) for k, v in SETS.items()} if pick else json.loads(rows.read_text())
with ThreadPoolExecutor(4) as p: got = {k: [q for q in p.map(lambda n, k=k: row(k, n), v) if q][:N] for k, v in want.items()}
if pick: rows.write_text(json.dumps({k: [int(q["id"].split("-")[1]) for q in v] for k, v in got.items()}) + "\n")
(O / "public.json").write_text(json.dumps([q for v in got.values() for q in v], indent=1, ensure_ascii=False)); print({k: len(v) for k, v in got.items()})
