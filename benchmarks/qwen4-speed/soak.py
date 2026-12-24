#!/usr/bin/env python3
"""Does the server ever freeze? soak.py HOST MINUTES [OUT.json]    (MODEL in the environment, default qwen4)

Two-card Qwen4 could stop dead on Radiance up to 2.10.1 (its issue 1008: both cards at 100%, no tokens), after 20 to 60 minutes of agent traffic, and the setup
here changes which kernels run chained, so it gets a long mixed run: one to four saved coding sessions at once (the number changes every 30 s), short ones and
ones of 26K to 103K tokens, replies of up to 100 to 1,200 tokens, one stream in seven cut off by the client. No token on any open request for 60 s is a freeze:
it says so and stops, and leaves the server as it is to be looked at. (One request may wait longer than that while others are answered: a 119K-token prompt behind
other long ones did on Gemma. The longest such wait is reported; a request that hears nothing for 300 s counts as an error.)"""
import json, os, random, sys, threading, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent; EVAL = HERE.parent / "agent-eval"; sys.path.insert(0, str(EVAL)); import agent_eval as ae  # noqa: E402
HOST, MIN, OUT = sys.argv[1], float(sys.argv[2]), (sys.argv[3] if len(sys.argv) > 3 else None); MODEL = os.environ.get("MODEL", "qwen4"); ACTIVE = [1, 2, 4, 1, 3, 2, 4, 1]


def sessions():
    for d in ("qwen4-35B-A3B-iq6r-think", "cascade3-30B-A3B-iq6r-think", "mistral5-nano-iq8r-think"):
        for f in sorted((EVAL / "results" / d / "runs").glob("*.json")):
            task = ae.load_task(f.stem.rsplit("-r", 1)[0]); msgs = [{"role": "system", "content": ae.SYSTEM}, {"role": "user", "content": task["prompt"].strip()}]; prompts, pending = [], []
            for x in json.loads(f.read_text())["log"]:
                if "turn" in x:
                    prompts.append(list(msgs)); pending = list(x["tool_calls"]); m = {"role": "assistant", "content": x["content"] or ""}
                    if x["tool_calls"]: m["tool_calls"] = x["tool_calls"]
                    if x["reasoning"]: m["reasoning_content"] = x["reasoning"]
                    msgs.append(m)
                elif pending: c = pending.pop(0); msgs.append({"role": "tool", "tool_call_id": c.get("id", ""), "name": x["tool"], "content": x["result"]})
            if len(prompts) > 3: yield prompts


S = list(sessions()); t0 = time.time(); end = t0 + 60 * MIN; lock = threading.Lock(); seen = {}; T = dict(requests=0, cut=0, tokens=0, errors=[], gap=0.0, first=0.0, prompt=0); frozen = threading.Event()


def ask(k, msgs, rng):
    body = {"model": MODEL, "messages": msgs, "tools": ae.TOOLS, "max_tokens": rng.choice([100, 400, 400, 1200]), "chat_template_kwargs": {"enable_thinking": True}, "seed": rng.randrange(1 << 30),
            "stream": True, "stream_options": {"include_usage": True}}
    cut = rng.randrange(5, 200) if rng.random() < 1 / 7 else None; n = 0; t = last = time.time(); seen[k] = last; usage = {}; gap = first = 0.0
    try:
        with urllib.request.urlopen(urllib.request.Request(HOST + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=300) as r:
            for line in r:
                if not line.startswith(b"data: {"): continue
                d = json.loads(line[6:]); usage = d.get("usage") or usage; now = time.time()
                if not first: first = now - t
                else: gap = max(gap, now - last)
                last = seen[k] = now; n += 1
                if cut and n >= cut: break
    except Exception as e: T["errors"].append(f"{time.time() - t0:.0f} s: {e!r}")  # noqa: E722
    seen.pop(k, None)
    with lock:
        T["requests"] += 1; T["cut"] += bool(cut and n >= cut); T["tokens"] += usage.get("completion_tokens", n); T["prompt"] += usage.get("prompt_tokens", 0); T["gap"] = max(T["gap"], gap); T["first"] = max(T["first"], first)


def worker(k):
    rng = random.Random(k)
    while time.time() < end and not frozen.is_set():
        if k >= ACTIVE[int((time.time() - t0) / 30) % len(ACTIVE)]: time.sleep(0.2); continue
        p = rng.choice(S); i = rng.randrange(1, len(p) - 1)
        for msgs in p[i:i + rng.randrange(1, 5)]:
            if time.time() < end and not frozen.is_set(): ask(k, msgs, rng)


W = [threading.Thread(target=worker, args=(k,), daemon=True) for k in range(max(ACTIVE))]; [w.start() for w in W]; said = 0
while any(w.is_alive() for w in W):
    time.sleep(1); late = [k for k, t in list(seen.items()) if time.time() - t > 60]
    if late and len(late) == len(seen): print(f"FROZEN after {(time.time() - t0) / 60:.1f} min: no token for 60 s on {len(late)} request(s); {T}", flush=True); frozen.set(); break
    if time.time() - t0 > said + 300: said += 300; print(f"  {said // 60} min: {T['requests']} requests, {T['tokens']} tokens, {len(T['errors'])} errors", flush=True)
steps = json.loads(urllib.request.urlopen(HOST + "/stats", timeout=10).read()).get("steps_decode") if not frozen.is_set() else None
print(f"{'FROZE' if frozen.is_set() else 'no freeze'} in {(time.time() - t0) / 60:.0f} min: {T['requests']} requests ({T['cut']} cut off by the client), {T['tokens']} tokens written, {T['prompt'] / 1e6:.1f}M prompt tokens, "
      f"{steps} steps, {len(T['errors'])} errors {T['errors'][:3]}; longest silence within a reply {T['gap']:.2f} s, longest wait for a first token {T['first']:.1f} s")
if OUT: Path(OUT).write_text(json.dumps({**T, "minutes": MIN, "steps": steps, "froze": frozen.is_set()}, indent=1))
sys.exit(frozen.is_set())
