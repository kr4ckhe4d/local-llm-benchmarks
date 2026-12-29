#!/usr/bin/env python3
"""picture-test.py MODEL [none|low|medium|high] [--sets a,b] [--tokens N] [--limit S] [--tag T]: asks MODEL every question of screens.json, charts.json and public.json (see make-screens.py, make-charts.py,
get-public.py), one question per request, four requests at once, with the preset's own sampling; grades the replies and writes results/MODEL.EFFORT[.T].json. HOST (default http://127.0.0.1:8090),
PICTURES (default /mnt/fast/picture-test). --tokens N only notes the picture budget the server was started with (Radiance's image-tokens; it takes none from a chat request); after --limit seconds no further question is asked. Before the questions it times four pictures alone, each new to the model, from request to first token.
`picture-test.py grade` grades the saved replies again."""
import base64, json, os, re, sys, time, unicodedata, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

D = Path(__file__).resolve().parent; P = Path(os.environ.get("PICTURES", "/mnt/fast/picture-test")); HOST = os.environ.get("HOST", "http://127.0.0.1:8090"); R = D / "results"
SHORT = {"screens": " Answer with just the answer, nothing else.", "charts": " Answer with just the answer, nothing else.", "eyechart": "", "realworldqa": "", **{k: "\nAnswer the question using a single word, number or phrase." for k in ("textvqa", "docvqa", "chartqa")}}
WORDS = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
# Second answers that the picture supports but the dataset doesn't list, found by going through every reply graded wrong; accepted from every model (as patterns on the normalised reply): the shirt does
# say "salle de bain"; the poster names two films; orange-red neon; Graciano is a red wine; the jersey says "Diamonds"; two sets of blue bars; 28:51 is a ratio; 51% prefer something else than Wi-Fi
# although the bars name only 31; "not reported" is no kind of taxation; both values of an "average" chart; every year asked for; "which survey" and "which day" answered with the one word; a sum worked out in the reply; the whole way through the flow chart
ALSO = {"textvqa-1030": "salle de bain", "textvqa-1590": "elephants? dre(a)?ms?", "textvqa-4843": "orange|(red orange|orange red|red-orange|orange-red)", "textvqa-1912": "red( wine)?", "textvqa-2443": "diamonds", "chartqa-502": "67%?", "chartqa-623": "28 ?(to|/|-)? ?51",
        "chartqa-635": "51%?", "chartqa-868": "4", "chartqa-237": r".*0\.17.*0\.23.*", "chartqa-1749": ".*5 ?828.*6 ?174.*", "docvqa-3206": "nutrition", "docvqa-176": "monday", "chartqa-749": r".*answer 59\.9|.*is 60% .*40\.5.*", "flow-2": ".*freight truck"}
# and what the rules let through although it is wrong, found by going through every reply graded right that isn't a plain match: a day for a subject, and refusals that name a number on the way
NOT = {"docvqa-4993": "examination day 1"}; REFUSAL = re.compile(r"\b(sorry|cannot|can't|unable to)\b|\b(does not|doesn't|is not|isn't) (contain|explicitly|identify|clearly|provide|show|visible|possible)")
norm = lambda s: " ".join(WORDS.get(w, w) for w in re.sub(r"[^\w.%/+*-]+", " ", re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFKD", s)).lower().replace(",", "").replace("’", "'").replace("'", "")).split() for w in [w.strip(".")] if w and w not in ("a", "an", "the"))  # noqa: E731
nums = lambda s: [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))", "", s).replace(",", "").replace("−", "-"))]  # noqa: E731
has = lambda s, a: re.search(rf"(?<![\w.-]){re.escape(a)}(?![\w-]|\.\d)", s) is not None  # noqa: E731


def dist(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1): q.append(min(p[j] + 1, q[-1] + 1, p[j - 1] + (x != y)))
        p = q
    return p[-1]


def grade(q, reply):
    """Right (1) or wrong (0); for an eye chart the list of right lines."""
    reply = reply.replace("**", "")
    if q["id"] in ALSO and re.fullmatch(ALSO[q["id"]], norm(reply)): return 1
    if q["id"] in NOT and re.fullmatch(NOT[q["id"]], norm(reply)) or q["set"] in ("textvqa", "docvqa", "chartqa") and REFUSAL.search(reply.lower().replace("’", "'")): return 0
    if q["set"] == "eyechart":
        got = [re.sub(r"^\W*\d{1,2}[.):]\s+", "", x).strip(" *`-") for x in reply.strip().splitlines() if x.strip(" *`-")]; return [int(i < len(got) and got[i].replace(" ", "").upper() == c) for i, c in enumerate(q["a"])]
    if q["set"] == "realworldqa":  # a letter, a number or one word
        w = re.findall(r"[a-z0-9]+", reply.lower()); a = q["a"][0].lower(); return int(bool(w) and (WORDS.get(w[0], w[0]) == WORDS.get(a, a) or " ".join(w) == " ".join(re.findall(r"[a-z0-9]+", a))))
    s = norm(reply); first = norm(re.split(r"(?<=[a-z*)])\.\s|\n", reply.strip())[0]); a = [norm(x) for x in q["a"]]; close = lambda x, y: x.replace(" ", "") == y.replace(" ", "")  # noqa: E731
    if not s: return 0
    if q.get("all"): return int(all(has(s, x) or has(s, x + ":00") or has(s, x + "00") for x in a) and not any(has(s, norm(x)) for x in q.get("not", [])))
    if "tol" in q: return int(bool(nums(reply)) and abs(nums(reply)[0] - float(q["a"][0])) <= q["tol"] * float(q["a"][0]))
    if q["set"] == "textvqa":
        top = max(set(a), key=a.count); return int(sum(close(s, x) for x in a) >= 2 or (has(first, top) and len(first.split()) <= len(top.split()) + 14))
    if q["set"] == "chartqa" and re.fullmatch(r"-?[\d,]+(\.\d+)?%?", q["a"][0]):
        v = nums(q["a"][0])[0]; g = nums(reply); return int(bool(g) and (g[0] == v if re.fullmatch(r"(19|20)\d\d", q["a"][0]) else abs(g[0] - v) <= .05 * abs(v)))
    if q["set"] in ("docvqa", "chartqa"):
        same = lambda x: re.sub(r"\D", "", x) == re.sub(r"\D", "", s) and 1 - dist(x, s) / max(len(x), len(s)) >= (.6 if re.search(r"\d", x) else .75) or len(x.split()) > 9 and 1 - dist(x, s) / max(len(x), len(s)) >= .9  # noqa: E731
        return int(any(same(x) or close(x, s) or (has(first, x) and len(first.split()) <= len(x.split()) + 14) for x in a))
    return int(any(s == x or (has(s, x) and len(s.split()) <= len(x.split()) + 8 and (not nums(x) or set(nums(s)) == set(nums(x)))) for x in a))


def load():
    qs = [q for f in (D / "screens.json", D / "charts.json", P / "public.json") for q in json.loads(f.read_text())]
    for q in qs: q["path"] = P / q["pic"] if q["pic"].startswith("public/") else D / ("charts" if q["set"] == "charts" else "screens") / q["pic"]
    for q in qs:
        if q["set"] == "realworldqa" and q["a"][0].lower() in ("yes", "no"): q["q"] = q["q"].split("\n")[0] + "\nPlease answer directly with yes or no."  # "a single word or number" got a "1" for yes
    return qs


def post(body, stream=False):
    req = urllib.request.Request(HOST + "/v1/chat/completions", json.dumps({**body, **({"stream": True, "stream_options": {"include_usage": True}} if stream else {})}).encode(), {"Content-Type": "application/json"}); t = time.time()
    with urllib.request.urlopen(req, timeout=900) as r:
        if not stream: return json.load(r), time.time() - t
        first, use = None, {}
        for line in r:
            if not line.startswith(b"data: {"): continue
            j = json.loads(line[6:]); use = j.get("usage") or use; d = (j.get("choices") or [{}])[0].get("delta") or {}
            if first is None and (d.get("content") or d.get("reasoning_content")): first = time.time() - t
        return {"usage": use}, first


def body(q):
    b = {"model": MODEL, "max_tokens": 4000 if EFFORT == "none" else 16000, "reasoning_effort": EFFORT, "messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": f"data:image/{'png' if q['path'].suffix == '.png' else 'jpeg'};base64," + base64.b64encode(q["path"].read_bytes()).decode()}}, {"type": "text", "text": q["q"] + SHORT[q["set"]]}]}]}
    return b


def one(q):
    if LIMIT and time.time() - T0 > LIMIT: return None  # out of time: not asked, not counted
    try: r, s = post(body(q))
    except urllib.error.HTTPError as e: return {"id": q["id"], "error": f"HTTP {e.code} {e.read().decode()[:200]}"}
    except Exception as e: return {"id": q["id"], "error": repr(e)[:200]}
    m = r["choices"][0]["message"]; u = r.get("usage", {}); t = re.sub(r"<think>.*?</think>", "", m.get("content") or "", flags=re.S).strip()
    return {"id": q["id"], "ok": grade(q, t), "reply": t[:400], "in": u.get("prompt_tokens"), "out": u.get("completion_tokens"), "thought": len(m.get("reasoning_content") or ""), "s": round(s, 2), "end": r["choices"][0].get("finish_reason")}


def show(j):
    by = {}
    for a in j["answers"]: by.setdefault(a["id"][:-1].rstrip("-") if a["id"].startswith("eyechart") else QS[a["id"]]["set"], []).append(a)
    p = []
    for k, v in by.items():
        g = [a for a in v if "ok" in a]
        if k.startswith("eyechart"): p.append(f"letters{' on 4K' if '4k' in k else ''} " + " ".join(f"{z}px {sum(a['ok'][i] for a in g)}/{len(g)}" for i, z in enumerate(QS["eyechart1"]["sizes"])))
        else: p.append(f"{k} {sum(a['ok'] for a in g)}/{len(v)}")
    print(f"{j['model']} {j['effort']}{' tokens ' + str(j['tokens']) if j.get('tokens') else ''}: " + ", ".join(p) + f" | errors {sum('error' in a for a in j['answers'])}, cut {sum(a.get('end') == 'length' for a in j['answers'])}, empty {sum(a.get('reply') == '' for a in j['answers'])}, thought {sum(a.get('thought', 0) > 0 for a in j['answers'])}, {j.get('wall', 0):.0f} s | first token " + ", ".join(f"{k} {v[0]:.2f} s ({v[1]})" for k, v in j.get("alone", {}).items()), flush=True)


if __name__ == "__main__":
    A = sys.argv[1:]; opt = lambda k, d=None: A[A.index(k) + 1] if k in A else d  # noqa: E731
    Q = load(); QS = {q["id"]: q for q in Q}; R.mkdir(exist_ok=True)
    if A[0] == "grade":
        for f in sorted(R.glob("*.json")):
            j = json.loads(f.read_text())
            for a in j["answers"]:
                if "reply" in a: a["ok"] = grade(QS[a["id"]], a["reply"])
            f.write_text(json.dumps(j, ensure_ascii=False, indent=0) + "\n"); show(j)
        sys.exit()
    MODEL, EFFORT, TOKENS, LIMIT = A[0], (A[1] if len(A) > 1 and not A[1].startswith("--") else "none"), int(opt("--tokens", 0)), int(opt("--limit", 0)); sets = opt("--sets", "").split(",") if opt("--sets") else None; Q = [q for q in Q if not sets or q["set"] in sets]
    post({"model": MODEL, "max_tokens": 64, "reasoning_effort": "none", "messages": [{"role": "user", "content": "Say hello."}]}); alone = {}
    if EFFORT == "none":
        for k in ("terminal-1", "editor-1", "phone-1", "desktop4k-1"):
            u, s = post(body(QS[k]), True); alone[k.split("-")[0]] = [round(s or 0, 3), u["usage"].get("prompt_tokens")]
    T0 = t = time.time()
    with ThreadPoolExecutor(4) as p: ans = [a for a in p.map(one, Q) if a]
    j = {"model": MODEL, "effort": EFFORT, "tokens": TOKENS, "when": time.strftime("%F %T"), "wall": round(time.time() - t, 1), "alone": alone, "answers": ans}
    (R / f"{MODEL}.{EFFORT}{'.' + opt('--tag') if opt('--tag') else ''}.json").write_text(json.dumps(j, ensure_ascii=False, indent=0) + "\n"); show(j)
