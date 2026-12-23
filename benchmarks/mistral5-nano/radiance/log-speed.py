#!/usr/bin/env python3
"""Writing speed over a whole session, from Radiance's own request lines: log-speed.py SERVER_LOG... (tokens over writing time,
replies of 20 tokens or more). For the coding runs: benchmarks/agent-eval/run-mistral5-nano-*think/child.log."""
import re, sys

DONE = re.compile(r"done from .*prompt=(\d+) \(cache (\d+)\) gen=(\d+).*ttft=([\d.]+)s ([\d.]+) tok/s")
def speed(path):
    rows = [(int(m[3]), float(m[4]), float(m[5]), int(m[1])) for l in open(path, errors="replace") if (m := DONE.search(l)) and int(m[3]) >= 20]
    return dict(replies=len(rows), tokens=sum(r[0] for r in rows), tok_s=sum(r[0] for r in rows) / sum(r[0] / r[2] for r in rows),
                first=sorted(r[1] for r in rows)[len(rows) // 2], prompt=sorted(r[3] for r in rows)[len(rows) // 2])
if __name__ == "__main__":
    for p in sys.argv[1:]:
        s = speed(p); print(f"{p}: {s['tok_s']:.1f} tok/s over {s['tokens']} tokens in {s['replies']} replies; first token {s['first']:.2f} s, prompt {s['prompt']} tokens (medians)")
