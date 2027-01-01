"""Qwen4 on the local router. Every question and answer is kept in the character's folder (qwen/)."""
import threading, json, urllib.request, urllib.error, base64, re, time, pathlib, os
URL = os.environ.get("LLM_URL", "http://127.0.0.1:8090/v1/chat/completions"); MODEL = os.environ.get("LLM_MODEL", "qwen4-35B-A3B-radiance-iq6r-512k"); LOG = None
LOCK = threading.Lock(); COUNT = {}
def num(p):
    with LOCK: COUNT[p] = COUNT.get(p, max([int(x.name.split("-")[0]) for x in p.glob("[0-9]*-*.md")], default=-1)) + 1; return COUNT[p]
def img(p): b = pathlib.Path(p).read_bytes(); return {"type": "image_url", "image_url": {"url": f"data:image/{'jpeg' if str(p).endswith('jpg') else 'png'};base64," + base64.b64encode(b).decode()}}
def chat(msgs, think=True, max_tokens=24000, temperature=None, tag="ask", timeout=600):
    d = dict(model=MODEL, messages=msgs, max_tokens=max_tokens, chat_template_kwargs=dict(enable_thinking=bool(think)))
    if temperature is not None: d["temperature"] = temperature
    t = time.time()
    try: r = json.load(urllib.request.urlopen(urllib.request.Request(URL, json.dumps(d).encode(), {"Content-Type": "application/json"}), timeout=timeout))
    except urllib.error.HTTPError as e: raise RuntimeError(f"the model server said {e.code}: {e.read()[:500]!r}") from None
    m = r["choices"][0]["message"]; s = m.get("content") or ""; dt = time.time() - t
    if LOG: p = pathlib.Path(LOG); p.mkdir(exist_ok=True, parents=True); i = num(p); q = "\n".join(c if isinstance(c, str) else "\n".join(x.get("text", "[picture]") for x in c) for c in (x["content"] for x in msgs)); (p / f"{i:03d}-{tag}.md").write_text(f"# {tag}: {dt:.1f} s, {r.get('usage', {}).get('completion_tokens')} tokens, {r['choices'][0].get('finish_reason')}\n\n## Asked\n{q}\n\n## Thought\n{m.get('reasoning_content') or m.get('reasoning') or ''}\n\n## Answered\n{s}\n")
    return s
def user(*parts): return {"role": "user", "content": [p if isinstance(p, dict) else {"type": "text", "text": p} for p in parts]}
def find_json(s):
    m = re.findall(r"```(?:json)?\s*\n(.*?)```", s, re.S); s = m[-1] if m else s; i = min([k for k in (s.find("{"), s.find("[")) if k >= 0], default=-1)
    if i < 0: raise ValueError("no JSON in the answer")
    return json.JSONDecoder().raw_decode(s[i:])[0]
def ask_json(parts, check=None, tries=3, **k):
    """asks until the answer is JSON that passes check(answer) (which returns a list of complaints)"""
    ms = [user(*parts)]
    for i in range(tries):
        s = chat(ms, **k)
        try: a = find_json(s); bad = check(a) if check else []
        except Exception as e: a = None; bad = [f"not valid JSON: {e}"]
        if not bad: return a
        ms += [{"role": "assistant", "content": s}, user("That can't be used:\n- " + "\n- ".join(map(str, bad[:12])) + "\nSend the whole corrected JSON.")]
    raise SystemExit(f"Qwen4 gave no usable answer after {tries} tries: {bad[:5]}")
