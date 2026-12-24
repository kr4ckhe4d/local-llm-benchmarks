#!/usr/bin/env python3
"""Puts weights of a container on Hugging Face into a copy of one that is here, fetching only those weights (the n-gram table alone is 20 GB of either file).

    take-weights.py fetch REPO FILE PART.rad PATTERN    fills PART.rad (made by rad-remote.py: the header and tables, sparse) with every weight whose name fits
                                                        the regular expression; can be started again; prints a sha256 of the bytes as they came and as read back
    take-weights.py mix OURS.rad PART.rad OUT.rad PATTERN    writes OUT.rad: OURS with those weights replaced, everything else (table, MTP drafter, vision) as it was

Both files must hold the same weights by name and shape, and the same metadata apart from a drafter's.
"""
import concurrent.futures as cf, hashlib, importlib.util, json, os, re, sys, threading, time, urllib.request
from pathlib import Path

spec = importlib.util.spec_from_file_location("ad", Path(__file__).with_name("add-drafter.py")); ad = importlib.util.module_from_spec(spec); spec.loader.exec_module(ad)
WORKERS, SEG = int(os.environ.get("WORKERS", 32)), 32 << 20


def chosen(r, pat): return [e for e in r.dir if re.fullmatch(pat, r.s(e[0]).decode())]


def fetch(repo, name, part, pat):
    r = ad.Rad(part); spans = sorted((e[16], e[16] + e[17]) for e in chosen(r, pat)); runs = []
    for a, b in spans:  # neighbours and small gaps in one request
        if runs and a - runs[-1][1] <= 1 << 16: runs[-1][1] = max(b, runs[-1][1])
        else: runs.append([a, b])
    segs = [(x, min(x + SEG, b)) for a, b in runs for x in range(a, b, SEG)]; log = Path(str(part) + ".done"); done = {}
    if log.exists(): done = {tuple(d[:2]): d[2] for d in map(json.loads, log.read_text().splitlines())}
    todo = [s for s in segs if s not in done]; total = sum(b - a for a, b in todo); print(f"{len(spans)} weights, {sum(b - a for a, b in segs) / 1e9:.2f} GB in {len(runs)} runs; {total / 1e9:.2f} GB to fetch", flush=True)
    url = f"https://huggingface.co/{repo}/resolve/main/{name}"; lock = threading.Lock(); state = {"got": 0, "real": None}; fd = os.open(part, os.O_RDWR)

    def real(old=None):
        with lock:
            if state["real"] in (None, old): state["real"] = urllib.request.urlopen(urllib.request.Request(url, headers={"Range": "bytes=0-0", "User-Agent": "curl/8"}), timeout=60).geturl()
            return state["real"]

    def one(seg):
        a, b = seg; u = real()
        for attempt in range(12):
            try:
                x = urllib.request.urlopen(urllib.request.Request(u, headers={"Range": f"bytes={a}-{b - 1}", "User-Agent": "curl/8"}), timeout=20); buf = bytearray(); t = time.time()
                while len(buf) < b - a:
                    c = x.read(min(1 << 20, b - a - len(buf)))
                    if not c: raise OSError("short")
                    buf += c
                    if time.time() - t > 15 and len(buf) / (time.time() - t) < 3e5: raise OSError("slow")  # a stuck connection: take a new one
                h = hashlib.sha256(buf).hexdigest(); os.pwrite(fd, buf, a)
                with lock: state["got"] += b - a; done[seg] = h; open(log, "a").write(json.dumps([a, b, h]) + "\n")
                return
            except Exception as e:  # noqa: BLE001
                if attempt == 11: raise
                time.sleep(min(2 ** attempt, 20)); u = real(u) if "403" in str(e) else u
    t0 = time.time()
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        fs = [ex.submit(one, s) for s in todo]
        while not all(f.done() for f in fs):
            time.sleep(10); print(f"{state['got'] / 1e9:6.2f} of {total / 1e9:.2f} GB, {state['got'] / (time.time() - t0) / 1e6:.0f} MB/s", flush=True)
        for f in fs: f.result()
    os.fsync(fd); os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
    bad = [s for s in segs if hashlib.sha256(os.pread(fd, s[1] - s[0], s[0])).hexdigest() != done[s]]
    print("read back:", f"{len(bad)} segments differ {bad[:3]}" if bad else f"all {len(segs)} segments as they came", flush=True); sys.exit(bool(bad))


def mix(ours, part, out, pat):
    base, new = ad.Rad(ours), ad.Rad(part); ad.STR = next(kv[1] for kv in base.meta if base.s(kv[0]) == b"architectures")
    bm, nm = ({r.s(kv[0]): r.value(kv) for kv in r.meta} for r in (base, new)); differ = {k for k in bm.keys() & nm.keys() if bm[k] != nm[k]}; assert not differ, differ
    take = {new.s(e[0]): e for e in chosen(new, pat)}; assert take and not base.off["prof"][1] and not base.off["aux"][1]
    strings, known = bytearray(base.strings), {}

    def intern(b):
        if not b: return 0
        if b not in known: known[b] = len(strings); strings.extend(b + b"\0")
        return known[b]
    encs, planes, entries, used, saved = list(base.encs), [], [], 0, 0; first = base.off["data"][0]; out = Path(out); tmp = out.with_suffix(".partial"); assert not out.exists(), f"{out} exists"
    with open(tmp, "wb", buffering=1 << 24) as f:
        f.write(base.m[:first]); pos = first  # the header (written again last), the vocabulary and room where the old tables were

        def pad(a):
            nonlocal pos
            n = ad.align(pos, a) - pos; f.write(b"\0" * n); pos += n
        # Ours first, then the taken ones, each in its own file's order: a layer's experts must stand together, numbered from 0, both in the directory and in the data
        # (core/format/radfile.cpp, index_experts), and an expert kept whole at 16 bits has no number, so the two files number theirs differently
        old = {base.s(e[0]): e for e in base.dir}
        for r, e in [(base, e) for e in base.dir if base.s(e[0]) not in take] + [(new, e) for e in new.dir if new.s(e[0]) in take]:
            name = r.s(e[0]); off, size = e[16], e[17]; blob = r.encs[e[3]]; quant = e[1:3]
            if r is new:
                o = old[name]; assert o[4:12] == e[4:12], (name, o, e); used += 1; saved += o[17] - size; quant = (intern(r.s(e[1])), intern(r.s(e[2])))  # rank, shape, layer
            if blob not in encs: encs.append(blob)
            pad(4096); start, mine = pos, len(planes); f.write(r.m[off:off + size]); pos += size
            for po, pb in r.planes[e[15]:e[15] + e[14]]: assert off <= po and po + pb <= off + size; planes.append((start + po - off, pb))
            entries.append(ad.ENTRY.pack(old[name][0], *quant, encs.index(blob), e[4], *e[5:14], e[14], mine, start, size, 0, 0))
        assert used == len(take) and len(entries) == len(base.dir), (used, len(take), len(entries))
        secs = dict(base.off); secs["data"] = (first, pos - first)
        for sec, blob, count in (("str", bytes(strings), len(strings)), ("meta", base.m[base.off["meta"][0]:base.off["meta"][0] + base.off["meta"][1] * ad.KV.size], base.off["meta"][1]),
                                 ("dir", b"".join(entries), len(entries)), ("plane", b"".join(ad.PLANE.pack(*p) for p in planes), len(planes)), ("enc", b"".join(encs), len(encs))):
            pad(4096); secs[sec] = (pos, count); f.write(blob); pos += len(blob)
        h = list(base.head); h[2] = pos; h[8:26] = [x for s in ad.SECTIONS for x in secs[s]]
        f.flush(); os.fsync(f.fileno()); f.seek(0); f.write(ad.HEAD.pack(*h)); f.flush(); os.fsync(f.fileno())
    os.rename(tmp, out); print(f"wrote {out}: {used} weights replaced, {saved / 1e9:.2f} GB smaller, {pos / 1e9:.2f} GB")


if __name__ == "__main__": {"fetch": fetch, "mix": mix}[sys.argv[1]](*sys.argv[2:])
