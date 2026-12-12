"""Summarise a Radiance --profile-ops table (the last one in a server log): launches and device time a decode step,
grouped by op. Usage: summarize.py LOG [rank]"""
import re, sys, collections
log = open(sys.argv[1]).read(); rank = sys.argv[2] if len(sys.argv) > 2 else "0"
blocks = re.findall(rf"per-op timing, rank {rank}\..*?\n\s+total\s+([\d.]+)\s+\(waited ([\d.]+)", log, re.S)
start = [m.start() for m in re.finditer(rf"per-op timing, rank {rank}\.", log)][-1]
tab = log[start:re.compile(r"\n\s+total\s+[\d.]+\s+\(waited").search(log, start).start()]
rows = re.findall(r"^\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+(dev|host)\s+(\S+)\s+([\d.]+)\s+(\S+)\s+(.*?)\s+#(\d+)\s+(\S+)$", tab, re.M)
steps = collections.Counter(int(r[0]) for r in rows).most_common(1)[0][0]   # the call count most ops share
by = collections.defaultdict(lambda: [0, 0.0, 0.0, set()])
tot_ms = tot_calls = wait = 0.0
for calls, ms, us, site, join, w, op, geom, idx, wname in rows:
    calls, ms = int(calls), float(ms)
    key = op + (" [host]" if site == "host" else "")
    by[key][0] += calls; by[key][1] += ms; by[key][2] += float(w) * calls / 1000; by[key][3].add(geom[:70])
    tot_ms += ms; tot_calls += calls; wait += float(w) * calls / 1000
print(f"{sys.argv[1].split('/')[-1]} rank {rank}: {steps} steps (most common call count), {len(rows)} distinct op instances")
print(f"per step: {tot_calls/steps:.0f} launches, {tot_ms/steps:.3f} ms device/host op time, {wait/steps:.3f} ms lane waits")
print(f"{'op':34s} {'launch/step':>11s} {'ms/step':>8s} {'share':>6s} {'us/launch':>9s}")
for k, (c, ms, w, g) in sorted(by.items(), key=lambda kv: -kv[1][1])[:30]:
    print(f"{k:34s} {c/steps:11.1f} {ms/steps:8.3f} {100*ms/tot_ms:5.1f}% {1000*ms/c:9.2f}")
