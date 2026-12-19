#!/usr/bin/env python3
"""Sends video-probe.mp4 (make-clip.sh) to one model through the router as an OpenAI video_url part and grades the
answer: the code 5193, the red square moving left to right, the blue background with a yellow square, 42, and the
order of the four parts. Usage: video-test.py MODEL [EFFORT]"""
import base64, json, re, sys, time, urllib.request, pathlib
HOST, MODEL = "http://127.0.0.1:8090", sys.argv[1]
EFFORT = sys.argv[2] if len(sys.argv) > 2 else "low"
vid = base64.b64encode((pathlib.Path(__file__).parent / "video-probe.mp4").read_bytes()).decode()
q = ("This is an 8-second video. Describe what happens in it, in order from start to end. Then answer on separate "
     "lines: CODE: the exact code shown. MOTION: what moves, its colour, and the direction it moves. MIDDLE: the "
     "background colour and the object shown in the middle part. MATH: the answer to the arithmetic shown.")
body = {"model": MODEL, "max_tokens": 12288, "temperature": 0.0, "reasoning_effort": EFFORT,
        "messages": [{"role": "user", "content": [
            {"type": "video_url", "video_url": {"url": "data:video/mp4;base64," + vid}},
            {"type": "text", "text": q}]}]}
req = urllib.request.Request(HOST + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
t = time.time()
try:
    r = json.load(urllib.request.urlopen(req, timeout=1800))
except urllib.error.HTTPError as e:
    print(f"{MODEL}: HTTP {e.code}: {e.read().decode()[:600]}"); sys.exit(1)
dt = time.time() - t; m = r["choices"][0]["message"]; a = m.get("content") or ""; low = a.lower()
line = lambda k: (re.search(rf"^\W*{k}\W*:?(.*)$", a, re.I | re.M) or [None, ""])[1].lower()
checks = {
    "code 5193": "5193" in line("code") or "video-5193" in low,
    "red moves left->right": "red" in line("motion") and "right" in line("motion")
                             and not re.search(r"right\W+to\W+(the\W+)?left|leftward|to the left", line("motion")),
    "blue + yellow middle": "blue" in line("middle") and "yellow" in line("middle"),
    "math 42": bool(re.search(r"(?<!\d)42(?!\d)", line("math"))),
}
math = re.search(r"7\s*x\s*6|42", low)
pos = [low.find("video-"), low.find("red"), low.find("blue"), math.start() if math else -1]
checks["order"] = all(p >= 0 for p in pos) and pos == sorted(pos)
u = r.get("usage", {})
print(f"== {MODEL}  {dt:.1f} s  prompt {u.get('prompt_tokens')} tok  thinking {len(m.get('reasoning_content') or '')} chars")
print(a.strip() or f"(no answer; finish {r['choices'][0].get('finish_reason')}; thinking ends: ...{(m.get('reasoning_content') or '')[-700:]})"); print()
print(f"score {sum(checks.values())}/5: " + ", ".join(f"{k} {'ok' if v else 'MISS'}" for k, v in checks.items()))
