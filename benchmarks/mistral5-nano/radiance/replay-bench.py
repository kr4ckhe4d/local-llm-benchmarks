#!/usr/bin/env python3
"""Speed of NemoChonk Nano on the coding work it really does: replays saved agent-eval conversations.

For each of the 8 hardest tasks, one saved run (results/mistral5-nano-iq8r-think, thinking on, effort high) is rebuilt
turn by turn (reasoning, tool calls and tool results; the log keeps the first 4,000 characters of a result), and
--turns consecutive replies from the middle of it are generated again with the same request agent_eval.py sends: tools,
thinking on, effort high, the server's own sampling (temperature 1.0, min-p 0.005). The first request of a conversation
reads its prompt cold, the next ones hit the prefix cache, as in a session. Sampled text differs between setups, so
compare totals, and repeat (--rep changes the seeds) before believing a few percent.

Prints decode tok/s (tokens after the first / time after the first), first-token times, and the server's draft counters.
"""
import argparse, json, re, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "agent-eval"))
import agent_eval as ae  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--host", default="http://127.0.0.1:8060"); p.add_argument("--model", default="mistral5")
p.add_argument("--runs-dir", default=str(HERE.parents[1] / "agent-eval/results/mistral5-nano-iq8r-think/runs"))
p.add_argument("--turns", type=int, default=3); p.add_argument("--max-tokens", type=int, default=400)
p.add_argument("--start", type=float, default=0.45, help="how far into the conversation the replies start, 0 to 1")
p.add_argument("--rep", type=int, default=1, help="which saved run (r1..r3) and which seeds")
p.add_argument("--effort", default="high"); p.add_argument("--json")
p.add_argument("--reads", action="store_true", help="also report what each card read from RAM while writing (samples /stats, so not for timing)")
p.add_argument("--skip", default="", help="tasks to leave out, comma-separated")
p.add_argument("--temperature", type=float, help="instead of the server's own; 0 gives every setup nearly the same text, so drafts accepted can be compared")
a = p.parse_args()


def conversations():
    for f in sorted(Path(a.runs_dir).glob(f"*-r{a.rep}.json")):
        if f.stem.rsplit("-r", 1)[0] in a.skip.split(","): continue
        task = ae.load_task(f.stem.rsplit("-r", 1)[0]); log = json.loads(f.read_text())["log"]
        msgs = [{"role": "system", "content": ae.SYSTEM}, {"role": "user", "content": task["prompt"].strip()}]
        prompts, pending = [], []
        for x in log:
            if "turn" in x:
                prompts.append(list(msgs)); pending = list(x["tool_calls"])
                m = {"role": "assistant", "content": x["content"] or ""}
                if x["tool_calls"]: m["tool_calls"] = x["tool_calls"]
                if x["reasoning"]: m["reasoning_content"] = x["reasoning"]
                msgs.append(m)
            elif pending:
                c = pending.pop(0)
                msgs.append({"role": "tool", "tool_call_id": c.get("id", ""), "name": x["tool"], "content": x["result"]})
        start = max(1, min(int(a.start * len(prompts)), len(prompts) - a.turns))
        yield f.stem, prompts[start:start + a.turns]


READS = {"steps": 0, "ns": 0, "ranks": {}}


def stats(sign):
    """Adds (or takes away) the engine's running totals: writing steps, and per card the experts picked, found in VRAM, bytes read"""
    d = json.loads(urllib.request.urlopen(a.host + "/stats", timeout=10).read())
    READS["steps"] += sign * d["steps_decode"]; READS["ns"] += sign * d["step_ns_decode"]
    for i, r in enumerate(d["link"]["ranks"]):
        x = READS["ranks"].setdefault(i, [0, 0, 0])
        for k, key in enumerate(("routed", "routed_resident", "stream_bytes")): x[k] += sign * r[key]


def ask(msgs, seed):
    body = {"model": a.model, "messages": msgs, "tools": ae.TOOLS, "tool_choice": "auto", "max_tokens": a.max_tokens,
            "chat_template_kwargs": {"enable_thinking": True}, "reasoning_effort": a.effort, "seed": seed,
            "stream": True, "stream_options": {"include_usage": True}, **({} if a.temperature is None else {"temperature": a.temperature})}
    req = urllib.request.Request(a.host + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.perf_counter(); first = last = None; usage = {}
    with urllib.request.urlopen(req, timeout=300) as r:
        for line in r:
            if not line.startswith(b"data: ") or line.startswith(b"data: [DONE]"): continue
            d = json.loads(line[6:]); usage = d.get("usage") or usage
            if d.get("choices") and any(d["choices"][0].get("delta", {}).get(k) for k in ("content", "reasoning_content", "tool_calls")):
                last = time.perf_counter()
                if a.reads and not first: stats(-1)
                first = first or last
    if a.reads and first: time.sleep(0.3); stats(1)
    n = usage.get("completion_tokens", 0); cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
    return {"prompt": usage.get("prompt_tokens", 0), "cached": cached, "gen": n, "ttft": first - t0, "decode": last - first}


def counters():
    try: t = urllib.request.urlopen(a.host + "/metrics", timeout=10).read().decode()
    except Exception: return {}
    return {m[1]: float(m[2]) for m in re.finditer(r"^(\S+)\s+([-+0-9.eE]+)$", t, re.M)}


ask([{"role": "user", "content": "Say hello."}], 1)  # first request after a load compiles and warms up; not counted
c0, rows = counters(), []
for i, (name, prompts) in enumerate(conversations()):
    for j, msgs in enumerate(prompts):
        r = ask(msgs, 1000 * a.rep + 10 * i + j); r.update(task=name, turn=j); rows.append(r)
c1 = counters()
dec = [r for r in rows if r["gen"] > 1 and r["decode"] > 0]
gen, sec = sum(r["gen"] - 1 for r in dec), sum(r["decode"] for r in dec)
cold, warm = [r for r in rows if r["turn"] == 0], [r for r in rows if r["turn"] > 0]
out = {"tok_s": gen / sec, "gen": gen, "decode_s": sec, "requests": len(rows),
       "cold_ttft": sum(r["ttft"] for r in cold) / len(cold), "cold_prompt": sum(r["prompt"] for r in cold) / len(cold),
       "cold_prefill_tok_s": sum(r["prompt"] - r["cached"] for r in cold) / sum(r["ttft"] for r in cold),
       "warm_ttft": sum(r["ttft"] for r in warm) / max(1, len(warm)),
       "warm_fresh": sum(r["prompt"] - r["cached"] for r in warm) / max(1, len(warm)),
       "counters": {k: c1[k] - c0.get(k, 0) for k in c1 if re.search(r"draft|kv_stream|expert|link", k) and c1[k] != c0.get(k, 0)}, "rows": rows}
c = out["counters"]
pick = lambda s: next((v for k, v in c.items() if k.startswith("radiance:" + s)), None)  # noqa: E731
acc, dr = pick("draft_accepted_total"), pick("draft_tokens_total")
print(f"replay: decode {out['tok_s']:.1f} tok/s over {gen} tokens | first token {out['cold_ttft']:.2f} s cold "
      f"({out['cold_prompt']:.0f} tokens, {out['cold_prefill_tok_s']:.0f} tok/s), {out['warm_ttft']:.2f} s warm ({out['warm_fresh']:.0f} fresh)"
      + (f" | drafts accepted {acc:.0f}/{dr:.0f} = {100 * acc / dr:.0f}%, {gen / max(1, gen - acc):.2f} tokens a step" if acc and dr else ""))
if a.reads:
    n = max(1, READS["steps"])
    print(f"while writing ({READS['steps']} steps, {READS['ns'] / n / 1e6:.2f} ms each by the engine's clock):",
          "; ".join(f"card {i}: {r / n:.0f} experts used a step, {100 * (r - v) / max(1, r):.1f}% of them read from RAM, {b / n / 2**20:.0f} MiB a step"
                    for i, (r, v, b) in READS["ranks"].items()))
if a.json: Path(a.json).write_text(json.dumps(out, indent=1))
