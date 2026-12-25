#!/usr/bin/env python3
"""count-guesses.py SERVER.LOG REPLAY.JSON: adds up the guesses that the server made and kept (its log has a line per reply) and notes them in the replay's file."""
import json, re, sys
log, out = sys.argv[1:3]
n = [(int(a), int(b)) for a, b in re.findall(r"draft acceptance = [\d.]+ \( *(\d+) accepted / *(\d+) generated\)", open(log, errors="replace").read())]
j = json.load(open(out)); j["counters"] = {"draft_accepted_total": sum(a for a, _ in n), "draft_tokens_total": sum(b for _, b in n)}; json.dump(j, open(out, "w"))
steps = j["gen"] - j["counters"]["draft_accepted_total"]
print(f"{len(n)} replies, {j['counters']['draft_accepted_total']} of {j['counters']['draft_tokens_total']} guesses kept, {j['gen'] / steps:.2f} tokens a step, {1000 * j['decode_s'] / steps:.2f} ms a step, {j['tok_s']:.1f} tok/s")
