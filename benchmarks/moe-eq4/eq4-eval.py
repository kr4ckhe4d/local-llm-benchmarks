#!/usr/bin/env python3
"""Math battery for the MoE expert-count experiment (k and Eq. 4 of arXiv:2612.13386).

AIME 2025 (30, integer answers), HMMT Feb 2025 (30) and MATH-500 level 5 (134), thinking on, through a llama-server
OpenAI endpoint. One JSONL row per item; a rerun with the same output file resumes.

  eq4-eval.py run  --label k8 --out runs/k8-s1.jsonl --seed 1
  eq4-eval.py cmp  runs/k8-s1.jsonl runs/k16eq4-s1.jsonl
"""
import argparse, json, math, os, re, sys, time, threading, urllib.request
from concurrent.futures import ThreadPoolExecutor

DATA = os.environ.get("EQ4_DATA", os.path.expanduser("~/.cache/eq4-data"))
PROMPT = "{q}\n\nPlease reason step by step, and put your final answer within \\boxed{{}}."


def load_items(sets):
    items = []
    if "aime25" in sets:
        import pyarrow.parquet as pq
        for r in pq.read_table(f"{DATA}/aime25/data/train-00000-of-00001.parquet").to_pylist():
            items.append({"id": f"aime25-{int(r['problem_idx']):02d}", "q": r["problem"], "a": str(r["answer"])})
    if "hmmt25" in sets:
        import pyarrow.parquet as pq
        for r in pq.read_table(f"{DATA}/hmmt25/data/train-00000-of-00001.parquet").to_pylist():
            items.append({"id": f"hmmt25-{int(r['problem_idx']):02d}", "q": r["problem"], "a": str(r["answer"])})
    if "math5" in sets:
        for line in open(f"{DATA}/math500/test.jsonl"):
            r = json.loads(line)
            if r["level"] == 5:
                items.append({"id": "math5-" + r["unique_id"].replace("/", "_").removesuffix(".json"), "q": r["problem"], "a": r["answer"]})
    return items


def last_boxed(text):
    i = text.rfind("\\boxed")
    if i < 0:
        return None
    j = text.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return text[j + 1:k]
    return None


def grade_pred(item_id, gold, pred):
    # main thread only: math_verify times out with signals
    if pred is None:
        return False
    if item_id.startswith("aime"):
        m = re.sub(r"[^0-9]", "", pred)
        return m != "" and int(m) == int(gold)
    from math_verify import parse, verify
    try:
        return bool(verify(parse("$" + gold + "$"), parse("$" + pred + "$")))
    except Exception:
        return False


def grade(item, content):
    pred = last_boxed(content or "")
    return pred, grade_pred(item["id"], item["a"], pred)


def ask(args, item):
    body = {
        "messages": [{"role": "user", "content": PROMPT.format(q=item["q"])}],
        "max_tokens": args.max_tokens, "temperature": args.temp, "top_p": args.top_p, "top_k": args.top_k,
        "seed": args.seed, "reasoning_effort": args.effort,
    }
    req = urllib.request.Request(f"http://127.0.0.1:{args.port}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=7200) as r:
        resp = json.load(r)
    dt = time.time() - t0
    ch = resp["choices"][0]
    content = ch["message"].get("content") or ""
    u = resp.get("usage", {})
    return {"id": item["id"], "label": args.label, "seed": args.seed, "correct": None, "pred": last_boxed(content), "gold": item["a"],
            "reasoning_chars": len(ch["message"].get("reasoning_content") or ""), "content": content[-2000:],
            "finish": ch.get("finish_reason"), "completion_tokens": u.get("completion_tokens"),
            "prompt_tokens": u.get("prompt_tokens"), "wall_s": round(dt, 2),
            "timings": resp.get("timings")}


def cmd_run(args):
    items = load_items(args.sets.split(","))
    done = set()
    if os.path.exists(args.out):
        done = {json.loads(l)["id"] for l in open(args.out) if l.strip()}
    if args.limit:
        items = items[:args.limit // 2] + items[-(args.limit - args.limit // 2):]
    todo = [it for it in items if it["id"] not in done]
    print(f"# {args.label}: {len(items)} items, {len(done)} done, {len(todo)} to run", flush=True)
    lock = threading.Lock()
    t0 = time.time()
    with open(args.out, "a") as f, ThreadPoolExecutor(args.parallel) as ex:
        for row in ex.map(lambda it: ask(args, it), todo):
            row["correct"] = grade_pred(row["id"], row["gold"], row["pred"])
            with lock:
                f.write(json.dumps(row) + "\n"); f.flush()
                print(f"{row['id']:<34} {'OK ' if row['correct'] else 'BAD'} {row['finish']:<6} {row['completion_tokens']:>6} tok {row['wall_s']:>7.1f} s", flush=True)
    with open(args.out + ".wall", "a") as f:
        f.write(json.dumps({"label": args.label, "items": len(todo), "wall_s": round(time.time() - t0, 1)}) + "\n")
    summarize(args.out)


def rows_of(path):
    return {r["id"]: r for r in (json.loads(l) for l in open(path) if l.strip())}


def summarize(path):
    rows = rows_of(path)
    walls = [json.loads(l) for l in open(path + ".wall")] if os.path.exists(path + ".wall") else []
    for prefix in ("aime25", "hmmt25", "math5", ""):
        sel = [r for k, r in rows.items() if k.startswith(prefix)]
        if not sel:
            continue
        n, c = len(sel), sum(r["correct"] for r in sel)
        toks = sum(r["completion_tokens"] or 0 for r in sel)
        trunc = sum(r["finish"] == "length" for r in sel)
        se = 100 * math.sqrt(c / n * (1 - c / n) / n)
        print(f"{prefix or 'all':<7} {c:>3}/{n:<3} = {100*c/n:5.1f}% (SE {se:.1f})  tokens {toks:>9,}  mean {toks/n:7.0f}  truncated {trunc}")
    if walls:
        print(f"wall    {sum(w['wall_s'] for w in walls):,.0f} s over {len(walls)} sessions")


def cmd_regrade(args):
    rows = [json.loads(l) for l in open(args.path) if l.strip()]
    for r in rows:
        r["correct"] = grade_pred(r["id"], r["gold"], r["pred"])
    with open(args.path, "w") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)
    summarize(args.path)


def cmd_cmp(args):
    a, b = rows_of(args.a), rows_of(args.b)
    ids = sorted(set(a) & set(b))
    only_a = sum(a[i]["correct"] and not b[i]["correct"] for i in ids)
    only_b = sum(b[i]["correct"] and not a[i]["correct"] for i in ids)
    n = only_a + only_b
    # exact two-sided McNemar (binomial on the discordant pairs)
    p = min(1.0, 2 * sum(math.comb(n, k) for k in range(0, min(only_a, only_b) + 1)) / 2 ** n) if n else 1.0
    ca, cb = sum(a[i]["correct"] for i in ids), sum(b[i]["correct"] for i in ids)
    ta = sum(a[i]["completion_tokens"] or 0 for i in ids); tb = sum(b[i]["completion_tokens"] or 0 for i in ids)
    print(f"paired items {len(ids)}: A {ca} ({100*ca/len(ids):.1f}%)  B {cb} ({100*cb/len(ids):.1f}%)  diff {100*(cb-ca)/len(ids):+.1f} pp")
    print(f"discordant: A only {only_a}, B only {only_b}, McNemar exact p = {p:.3f}")
    print(f"tokens: A {ta:,}  B {tb:,}  ({100*(tb-ta)/ta:+.1f}%)")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--label", required=True); r.add_argument("--out", required=True)
    r.add_argument("--sets", default="aime25,hmmt25,math5"); r.add_argument("--port", type=int, default=8181)
    r.add_argument("--parallel", type=int, default=4); r.add_argument("--seed", type=int, default=1)
    r.add_argument("--effort", default="high"); r.add_argument("--max-tokens", type=int, default=24576)
    r.add_argument("--temp", type=float, default=1.0); r.add_argument("--top-p", type=float, default=0.95)
    r.add_argument("--top-k", type=int, default=20); r.add_argument("--limit", type=int, default=0)
    s = sub.add_parser("sum"); s.add_argument("path")
    c = sub.add_parser("cmp"); c.add_argument("a"); c.add_argument("b")
    g = sub.add_parser("regrade"); g.add_argument("path")
    args = ap.parse_args()
    if args.cmd == "run":
        cmd_run(args)
    elif args.cmd == "regrade":
        cmd_regrade(args)
    elif args.cmd == "sum":
        summarize(args.path)
    else:
        cmd_cmp(args)


if __name__ == "__main__":
    main()
