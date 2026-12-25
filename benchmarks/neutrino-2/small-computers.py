#!/usr/bin/env python3
"""small-computers.py FOLDER AVX2_SERVER [CARD]: how fast Neutrino-2 is on smaller computers, tried on this one.

A smaller card is this one (CARD, 1 = R9700) told to use only so much of its memory, with the settings that neutrino.py picks for it. Fewer cores are fewer threads. An older processor is a
build without AVX-512 (AVX2_SERVER, a llama-server). Each gets the same six short requests, up to 200 tokens of reply each, thinking off, then a text of about 2,000 tokens to read.
Writes small-computers.json next to this file and prints a line for each (kept in small-computers.txt)."""
import json, subprocess, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.dont_write_bytecode = True
import neutrino as n

folder, avx2, card = Path(sys.argv[1]), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "1"
CODE = '''import csv
from dataclasses import dataclass


@dataclass
class Line:
    name: str
    price: float
    count: int


def read_lines(path):
    with open(path, newline="") as f:
        return [Line(r["name"], float(r["price"]), int(r["count"])) for r in csv.DictReader(f)]


def total(lines, discount=0.0):
    amount = sum(line.price * line.count for line in lines)
    return round(amount * (1 - discount), 2)


def report(path, discount=0.0):
    lines = read_lines(path)
    for line in lines:
        print(f"{line.name:20} {line.count:4} x {line.price:8.2f}")
    print("Total:", total(lines, discount))
'''
ASK = {"code": "Write a Python function that parses a log line like '2026-12-25 09:13:02 ERROR db: timeout after 30s' into a dict, with tests.",
       "chat": "My sourdough is dense every time. What should I check first?",
       "maths": "A bag has 5 red, 4 blue and 3 green balls. Three are drawn without replacement. What is the chance that all have different colours?",
       "German": "Schreibe eine kurze Geschichte über einen Leuchtturmwärter, der einen Brief findet.",
       "edit": "Rename the function `total` to `order_total` everywhere and add a docstring to it. Return the whole file.\n\n```python\n" + CODE + "```",
       "writing": "Write a scene in which two sisters argue about selling their parents' house."}
LONG = "Sum up this text in one sentence.\n\n" + "\n".join((HERE.parent.parent / "picture-test.md").read_text().split("\n")[:60])[:8000]


def ask(port, text, tokens):
    body = {"messages": [{"role": "user", "content": text}], "max_tokens": tokens, "seed": 7, "reasoning_effort": "none", "cache_prompt": False}
    r = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    a = json.load(urllib.request.urlopen(r, timeout=900)); return a["choices"][0]["message"]["content"], a["timings"]


def memory(pid):
    text = subprocess.run([sys.executable, "-c", (HERE / "memory.py").read_text(), str(pid)], capture_output=True, text=True).stdout
    return json.loads(text)


def try_out(label, settings, more=(), server=None, port=8094):
    command, env = n.server_command(folder, settings, port, page=False)
    if server: command[0] = server
    p = subprocess.Popen(command + list(more), env=env, stdout=open("/dev/null", "w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(600):
            try: urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1); break
            except OSError: time.sleep(0.25)
            if p.poll() is not None: raise SystemExit(f"{label}: no server")
        kinds, replies = {}, {}
        for k, q in ASK.items():
            replies[k], t = ask(port, q, 200); kinds[k] = [t["predicted_n"], round(t["predicted_ms"])]
        t = ask(port, LONG, 1)[1]
        row = {"label": label, "writes": round(1000*sum(a for a, _ in kinds.values())/sum(b for _, b in kinds.values()), 1), "reads": round(t["prompt_per_second"]), "read_tokens": t["prompt_n"],
               "kinds": {k: round(1000*a/b, 1) for k, (a, b) in kinds.items()}, "window": settings["window"], "outside": settings["outside"], **memory(p.pid)}
        return row, replies
    finally:
        p.terminate(); p.wait(30)


rows, texts = [], {}
def add(label, *a, **k):
    row, replies = try_out(label, *a, **k); rows.append(row); texts[label] = replies
    print(f"{label:44} writes {row['writes']:6.1f}  reads {row['reads']:5}  window {row['window']:6}  layers outside {row['outside']:2}  card {row['card_mib']:5} MiB  RAM {row['ram_mib']:5} MiB  {row['kinds']}", flush=True)

for gb in (8, 6, 4, 3):
    plan = n.plan_card({"free": gb*1024 - 150})
    add(f"{gb} GB card", {"card": card, "name": "", "batch": 512, **plan})
cpu = {"card": None, "name": "", "window": 16384, "outside": 0, "words": False, "batch": 512}
for t in (8, 6, 4): add(f"no card, {t} cores with AVX-512", cpu, ["-t", str(t)])
for t in (8, 6, 4): add(f"no card, {t} cores with AVX2", cpu, ["-t", str(t)], server=avx2)
same = [k for k in ASK if len({texts[f"{gb} GB card"][k] for gb in (8, 6, 4, 3)}) == 1]
print("replies that are the same, word for word, on all four card sizes:", len(same), "of", len(ASK))
(HERE / "small-computers.json").write_text(json.dumps({"when": time.strftime("%Y-%m-%d"), "same_replies": [len(same), len(ASK)], "rows": rows}, indent=1))
