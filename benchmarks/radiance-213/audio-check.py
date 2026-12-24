#!/usr/bin/env python3
"""audio-check.py HOST MODEL: does the model hear? Three of ALSA's spoken test sounds ("front left", "rear right", "front center") in one recording, to be written down."""
import base64, io, json, sys, time, urllib.request, wave

S = "/usr/share/sounds/alsa/"; out = io.BytesIO(); w = None
for n in ("Front_Left", "Rear_Right", "Front_Center"):
    with wave.open(S + n + ".wav") as f:
        if w is None: w = wave.open(out, "wb"); w.setparams(f.getparams())
        w.writeframes(f.readframes(f.getnframes()) + b"\0" * (f.getframerate() * f.getsampwidth() * f.getnchannels() // 2))
w.close(); t = time.time()
b = {"model": sys.argv[2], "max_tokens": 12288, "temperature": 0, "reasoning_effort": "none", "messages": [{"role": "user", "content": [
    {"type": "input_audio", "input_audio": {"data": base64.b64encode(out.getvalue()).decode(), "format": "wav"}}, {"type": "text", "text": "Write down the words spoken in this recording, nothing else."}]}]}
r = urllib.request.Request(sys.argv[1] + "/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"})
try: d = json.load(urllib.request.urlopen(r, timeout=300)); print(f"heard after {time.time() - t:.1f} s ({d['usage']['prompt_tokens']} prompt tokens): {d['choices'][0]['message']['content']!r}; spoken: front left, rear right, front center")
except urllib.error.HTTPError as e: print("refused:", e.code, e.read().decode()[:400])
