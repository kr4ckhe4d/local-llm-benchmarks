#!/usr/bin/env python3
"""same-text.py PORT_A PORT_B: sends the same requests with the same seeds to two servers and compares the replies word for word."""
import json, sys, urllib.request, concurrent.futures as cf, os
R = os.path.dirname(os.path.abspath(__file__)) + '/../../'
long1 = open(R + 'site/build.py').read()[:60000]; long2 = open(R + 'radiance-qwen4.md').read()[:50000]
tasks = [
    ('short code',   'Write a Python function that parses an ISO 8601 duration such as P3DT4H5M into seconds, with tests.', 0.6, 11),
    ('short prose',  'Explain in about 200 words why the sky is blue and sunsets are red.', 0.6, 12),
    ('greedy',       'List the first 25 prime numbers and explain in two sentences how the sieve of Eratosthenes finds them.', 0.0, 13),
    ('long code',    long1 + '\n\nSummarise what each function in this file does, one line each.', 0.6, 14),
    ('long greedy',  long2 + '\n\nWhich five facts in this text matter most to somebody who only wants to use the model?', 0.0, 15),
    ('json',         'Return a JSON object that describes three fictional employees (name, age, skills, address).', 0.6, 16),
]
def ask(port, t):
    name, text, temp, seed = t
    body = dict(model='x', messages=[dict(role='user', content=text)], max_tokens=700, temperature=temp, seed=seed, cache_prompt=False, chat_template_kwargs=dict(reasoning_effort='low'))
    r = urllib.request.Request(f'http://127.0.0.1:{port}/v1/chat/completions', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    d = json.load(urllib.request.urlopen(r, timeout=300)); m = d['choices'][0]['message']
    return (m.get('reasoning_content') or '') + '\n###\n' + (m.get('content') or ''), d['usage'], d.get('timings', {})
a, b = sys.argv[1:3]
with cf.ThreadPoolExecutor(2) as ex:
    runs = [ex.submit(lambda p: [ask(p, t) for t in tasks], p) for p in (a, b)]
    A, B = (r.result() for r in runs)
same = 0
for t, (x, ux, tx), (y, uy, ty) in zip(tasks, A, B):
    n = next((i for i, (c, d) in enumerate(zip(x, y)) if c != d), min(len(x), len(y)))
    eq = x == y; same += eq
    print(f"{t[0]:12s} {'the same' if eq else 'differs at character %d of %d' % (n, len(x))} | {ux['prompt_tokens']} tokens in, {ux['completion_tokens']} and {uy['completion_tokens']} out | {tx.get('predicted_per_second', 0):.0f} and {ty.get('predicted_per_second', 0):.0f} tok/s")
print(same, 'of', len(tasks), 'the same')
