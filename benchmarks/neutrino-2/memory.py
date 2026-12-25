# memory.py PID: the video memory and the RAM that a process holds, in MiB, as JSON (Radeon cards: from the driver's own count)
import glob, json, re, sys
pid, seen, m = sys.argv[1], set(), {}
for f in glob.glob(f"/proc/{pid}/fdinfo/*"):
    try: t = open(f).read()
    except OSError: continue
    c, d = re.search(r"drm-client-id:\s*(\d+)", t), re.search(r"drm-pdev:\s*(\S+)", t)
    if not c or (c[1], d[1]) in seen: continue
    seen.add((c[1], d[1]))
    for k in ("vram", "gtt"):
        x = re.search(rf"drm-memory-{k}:\s*(\d+) KiB", t)
        if x: m[k] = m.get(k, 0) + int(x[1])/1024
s = open(f"/proc/{pid}/status").read(); g = lambda k: int(re.search(rf"{k}:\s*(\d+)", s)[1])/1024
print(json.dumps({"card_mib": round(m.get("vram", 0)), "ram_mib": round(m.get("gtt", 0) + g("RssAnon") + (g("RssFile") if not m.get("vram") else 0))}))   # the model file's pages only where the processor reads them
