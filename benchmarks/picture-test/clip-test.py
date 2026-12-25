#!/usr/bin/env python3
"""clip-test.py MODEL [none|low|medium|high] [--runs N] [--tag T] [--extra JSON]: asks MODEL the twenty questions of clips.json about the four clips (see make-clips.py), N times (default 3), one question per
request, with the preset's own sampling; writes results/video/MODEL.EFFORT[.T].json. --extra adds fields to the request. `clip-test.py grade` grades the saved replies again."""
import base64, json, os, re, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

D = Path(__file__).resolve().parent; HOST = os.environ.get("HOST", "http://127.0.0.1:8090"); R = D / "results/video"; Q = json.loads((D / "clips.json").read_text()); QS = {q["id"]: q for q in Q}


def grade(q, t):
    s = " ".join(re.sub(r"[^\w.-]+", " ", t.lower()).split()); four = r"(?<![a-z])([a-d])[^a-z]*([a-d])[^a-z]*([a-d])[^a-z]*([a-d])(?![a-z])"
    if q["id"] == "screen-5": m = re.findall(four, s); return int(bool(m) and "".join(m[-1]) == q["a"][0][0])
    w = lambda x: re.search(rf"(?<!\w){re.escape(x)}(?!\w)", s) is not None  # noqa: E731
    return int(all(not any(map(w, g[1:])) if g[0] == "!" else any(map(w, g)) for g in q["a"]))


def one(a):
    q, k = a; t = time.time(); b = {"model": MODEL, "max_tokens": 4000 if EFFORT == "none" else 16000, "reasoning_effort": EFFORT, **EXTRA, "messages": [{"role": "user", "content": [
        {"type": "video_url", "video_url": {"url": "data:video/mp4;base64," + base64.b64encode((D / "clips" / q["clip"]).read_bytes()).decode()}}, {"type": "text", "text": q["q"] + " Answer briefly."}]}]}
    try: r = json.load(urllib.request.urlopen(urllib.request.Request(HOST + "/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=900))
    except urllib.error.HTTPError as e: return {"id": q["id"], "run": k, "error": f"HTTP {e.code} {e.read().decode()[:300]}"}
    except Exception as e: return {"id": q["id"], "run": k, "error": repr(e)[:200]}
    m = r["choices"][0]["message"]; c = re.sub(r"<think>.*?</think>", "", m.get("content") or "", flags=re.S).strip(); u = r.get("usage", {})
    return {"id": q["id"], "run": k, "ok": grade(q, c), "reply": c[:300], "in": u.get("prompt_tokens"), "out": u.get("completion_tokens"), "s": round(time.time() - t, 2), "end": r["choices"][0].get("finish_reason")}


def show(j):
    by = {}
    for a in j["answers"]: by.setdefault(a["id"].rsplit("-", 1)[0], []).append(a)
    print(f"{j['model']} {j['effort']}: " + ", ".join(f"{k} {sum(a.get('ok', 0) for a in v)}/{len(v)} ({v[0].get('in')} tok)" for k, v in by.items()) + f" | total {sum(a.get('ok', 0) for a in j['answers'])}/{len(j['answers'])}, errors {sum('error' in a for a in j['answers'])}, cut {sum(a.get('end') == 'length' for a in j['answers'])}, {j.get('wall', 0):.0f} s, alone " + ", ".join(f"{k} {v} s" for k, v in j.get("alone", {}).items()), flush=True)


if __name__ == "__main__":
    A = sys.argv[1:]; opt = lambda k, d=None: A[A.index(k) + 1] if k in A else d  # noqa: E731
    R.mkdir(parents=True, exist_ok=True)
    if A[0] == "grade":
        for f in sorted(R.glob("*.json")):
            j = json.loads(f.read_text())
            for a in j["answers"]:
                if "reply" in a: a["ok"] = grade(QS[a["id"]], a["reply"])
            f.write_text(json.dumps(j, ensure_ascii=False, indent=0) + "\n"); show(j)
        sys.exit()
    MODEL, EFFORT, EXTRA = A[0], (A[1] if len(A) > 1 and not A[1].startswith("--") else "none"), json.loads(opt("--extra", "{}")); t = time.time()
    first = [one((QS[c + "-1"], 0)) for c in ("screen", "screen", "shapes-a", "shapes-b", "coast")][1:]; t2 = time.time()  # each clip once alone; the first call also loads the model
    with ThreadPoolExecutor(2) as p: ans = list(p.map(one, [(q, k) for k in range(int(opt("--runs", 3))) for q in Q]))
    j = {"model": MODEL, "effort": EFFORT, "when": time.strftime("%F %T"), "wall": round(time.time() - t2, 1), "alone": {a["id"].rsplit("-", 1)[0]: a.get("s") for a in first}, "answers": ans, **({"extra": EXTRA} if EXTRA else {})}
    (R / f"{MODEL}.{EFFORT}{'.' + opt('--tag') if opt('--tag') else ''}.json").write_text(json.dumps(j, ensure_ascii=False, indent=0) + "\n"); show(j)
