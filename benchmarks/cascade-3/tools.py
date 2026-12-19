#!/usr/bin/env python3
"""Native tool calls through the router for a text-only model (Nemotron Cascade 3, 2026-12-19).
tools: a single call, two calls in one turn, then the tool result answered in text."""
import base64, json, sys, time, urllib.request
HOST, MODEL = "http://127.0.0.1:8090", sys.argv[1] if len(sys.argv) > 1 else "nemotron-cascade-3-30B-A3B-q8-256k"
def chat(body):
    body = {"model": MODEL, "max_tokens": 12288, "temperature": 0.0, "reasoning_effort": "low", **body}
    req = urllib.request.Request(HOST + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t = time.time(); r = json.load(urllib.request.urlopen(req, timeout=900)); return r, time.time() - t
TOOLS = [{"type": "function", "function": {"name": "get_weather", "description": "Current weather for a city",
          "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}]
msgs = [{"role": "user", "content": "What's the weather in Perth and in Tokyo right now? Use the tool for each city."}]
r, dt = chat({"messages": msgs, "tools": TOOLS})
m = r["choices"][0]["message"]; calls = m.get("tool_calls") or []
print(f"TOOLS {dt:.1f}s: {len(calls)} call(s):", [(c['function']['name'], c['function']['arguments']) for c in calls])
if calls:
    msgs.append({"role": "assistant", "content": m.get("content") or "", "tool_calls": calls})
    for c, w in zip(calls, ["31C, sunny", "8C, light rain"]):
        msgs.append({"role": "tool", "tool_call_id": c["id"], "content": w})
    r, dt = chat({"messages": msgs, "tools": TOOLS})
    print(f"ANSWER {dt:.1f}s: {r['choices'][0]['message']['content']}")
