#!/usr/bin/env python3
"""effort-probe.py HOST MODEL [LEVEL, default high]: does an explicit reasoning_effort reach the model's template, and is earlier thinking kept?

Sends requests shaped like agent-eval's (enable_thinking true plus a reasoning_effort), greedy. Exit 1 if LEVEL does not
think more than "low", so a run that means to test full thinking cannot start at the preset's default of low."""
import json, sys, urllib.request
host, model = sys.argv[1:3]; top = sys.argv[3] if len(sys.argv) > 3 else "high"
Q = "A farmer has 17 sheep, all but 9 run away, then he buys twice as many as are left. A shop sells pens at 3 for $2. " \
    "How many sheep has he now, and what do 18 pens cost? Check your answer."


def chat(msgs, effort=None, n=4096):
    b = {"model": model, "messages": msgs, "max_tokens": n, "temperature": 0, "chat_template_kwargs": {"enable_thinking": True}}
    if effort:
        b["reasoning_effort"] = effort
    r = json.loads(urllib.request.urlopen(urllib.request.Request(host + "/v1/chat/completions", json.dumps(b).encode(),
                                          {"Content-Type": "application/json"}), timeout=300).read())
    m = r["choices"][0]["message"]
    return len(m.get("reasoning_content") or ""), r["usage"], (m.get("content") or "").strip()


think = {}
for e in (None, "low", top):
    think[e], u, text = chat([{"role": "user", "content": Q}], e)
    print(f"effort {e or 'not named':10} thinking {think[e]:5} chars, reply {u['completion_tokens']} tokens, right {'27' in text and '12' in text}")
# the same history with and without the earlier thinking: more prompt tokens means the template keeps it
call = [{"id": "abcdefgh1", "type": "function", "function": {"name": "bash", "arguments": "{\"command\": \"ls\"}"}}]
hist = lambda extra: [{"role": "user", "content": "List the files."}, {"role": "assistant", "content": "", "tool_calls": call, **extra},
                      {"role": "tool", "tool_call_id": "abcdefgh1", "content": "a.py"}]
without = chat(hist({}), top, 1)[1]["prompt_tokens"]
kept = chat(hist({"reasoning_content": "I should look at the files first. " * 40}), top, 1)[1]["prompt_tokens"]
print(f"earlier thinking in the prompt: {'kept' if kept > without + 200 else 'dropped'} ({without} tokens without it, {kept} with)")
sys.exit(0 if think[top] > 1.5 * think["low"] else 1)
