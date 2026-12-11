"""Rebuild engine-bench JSON for an arm whose run stopped at an HTTP 400 before writing it (the both-cards arms: their
~11K / ~25K-token KV refused the 30K depth prompt), from the lines it printed. Usage: rebuild-json.py LOG ARM OUT"""
import json, re, sys
log, arm, outp = sys.argv[1:]
text = open(log).read()
sec = text[text.index(f"== {arm}: "):]
sec = sec[:sec.index("Traceback")] if "Traceback" in sec else sec
out = {"model": "qwen38-27b", "partial": f"rebuilt from {log.split('/')[-1]}: the run stopped at the 30K depth prompt (HTTP 400, KV too small)"}
rows = [dict(name=m[0], completion_tokens=int(m[1]), decode_tps=float(m[2]))
        for m in re.findall(r"^decode\s+(\w+)\s+run \d+\s+(\d+) tok\s+([\d.]+) tok/s", sec, re.M)]
out["decode"] = dict(rows=rows, tps=float(re.search(r"== decode: ([\d.]+) tok/s", sec).group(1)))
out["prefill"] = [dict(prompt_tokens=int(a), ttft=float(b), prefill_tps=float(c))
                  for a, b, c in re.findall(r"^prefill\s+(\d+) tok\s+ttft\s+([\d.]+) s\s+([\d.]+) tok/s", sec, re.M)]
out["depth"] = [dict(prompt_tokens=int(a), completion_tokens=int(b), decode_tps=float(c))
                for a, b, c in re.findall(r"^depth\s+(\d+) tok\s+(\d+) out\s+([\d.]+) tok/s", sec, re.M)]
open(outp, "w").write(json.dumps(out, indent=1)); print(outp, len(rows), "decode rows,", len(out["prefill"]), "prefill,", len(out["depth"]), "depth")
