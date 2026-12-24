#!/usr/bin/env python3
"""Puts a Radiance container together from the weights of others of the same model; nothing is converted, every weight is copied as it is stored.

    assemble.py OUT BASE [--drop REGEX] [--drop-meta REGEX] [--take DONOR REGEX] ... [--raw DIR]

OUT gets BASE's weights except those --drop matches, and DONOR's weights that its REGEX matches: one that BASE has too takes its place, a new one goes where
the first dropped weight was (at the end without one). --raw: files DIR/<weight>.bin hold the new bytes of a weight of BASE, in the encoding it has there
(fetch-bf16.py); they come before --take. BASE's strings and vocabulary stay where they are (the vocabulary names its strings by offset); the new
tables go behind the weights, as rad-convert --in-place puts them (abi/rad_format.h, core/format/radfile.cpp, Radiance 2.13.0). Metadata is BASE's, less what
--drop-meta matches. Afterwards every weight is read back from the disk and compared with where it came from.

Qwen4's own drafter (MTP) in place of a DFlash2 one:
    assemble.py OUT.rad DFLASH.rad --drop '^dflash[.]' --drop-meta '^draft[.]' --take MTP.rad '^(blk[.]40|mtp)[.]'
"""
import importlib.util, os, re, sys, time
from pathlib import Path

spec = importlib.util.spec_from_file_location("ad", Path(__file__).resolve().parents[1] / "qwen4-speed/add-drafter.py"); ad = importlib.util.module_from_spec(spec); spec.loader.exec_module(ad)


def options(args):
    paths, drop, drop_meta, takes, raw = [], None, None, [], {}
    while args:
        a = args.pop(0)
        if a == "--drop": drop = re.compile(args.pop(0))
        elif a == "--drop-meta": drop_meta = re.compile(args.pop(0))
        elif a == "--take": takes.append((ad.Rad(args.pop(0)), re.compile(args.pop(0))))
        elif a == "--raw": raw = {f.name[:-4]: f.read_bytes() for f in Path(args.pop(0)).glob("*.bin")}
        else: paths.append(a)
    return Path(paths[0]), paths[1], drop, drop_meta, takes, raw


def choose(base, drop, takes, raw):
    """the weights of the new file in order, as (container, entry)"""
    name = lambda r, e: r.s(e[0]).decode()  # noqa: E731
    have = {name(base, e): e for e in base.dir}; new, swap, parts, placed = [], {}, [], False
    assert all(n in have and len(b) == have[n][17] for n, b in raw.items()), "a --raw file fits no weight of BASE"
    for r, rx in takes:
        for e in r.dir:
            n = name(r, e)
            if not rx.search(n) or n in raw: continue
            if n in have and not (drop and drop.search(n)):
                assert have[n][4:12] == e[4:12] and have[n][13] == e[13], f"{n}: another shape or place in the two files"
                swap[n] = (r, e[:12] + have[n][12:13] + e[13:])  # its number is BASE's: a layer that keeps an expert aside counts the others without it
            else: new.append((r, e))
    for e in base.dir:
        n = name(base, e)
        if drop and drop.search(n):
            if not placed: parts += new; placed = True
        else: parts.append(swap.get(n, (base, e)))
    if not placed: parts += new
    names = [name(r, e) for r, e in parts]; assert len(set(names)) == len(names), "a weight comes twice"
    print(f"{len(parts)} weights: {len(parts) - len(new) - len(swap) - len(raw)} from {base.f.name.split('/')[-1]}, {len(swap)} replaced, {len(raw)} with new bytes, {len(new)} added, {len(have) + len(new) - len(parts)} left out", flush=True)
    return parts


def main():
    out, base_p, drop, drop_meta, takes, raw = options(sys.argv[1:]); base = ad.Rad(base_p); assert not out.exists(), f"{out} exists"
    ad.STR = next(kv[1] for kv in base.meta if base.s(kv[0]) == b"architectures"); parts = choose(base, drop, takes, raw)
    raw_of = lambda r, e: raw.get(r.s(e[0]).decode()) if r is base else None  # noqa: E731
    strings, known = bytearray(base.strings), {}
    def string(r, off):  # noqa: E306
        """a string of container r as an offset into the new file's strings, which begin with BASE's"""
        if r is base or not off: return off
        b = r.s(off)
        if b not in known: known[b] = len(strings); strings.extend(b + b"\0")
        return known[b]
    encs, planes, entries = list(base.encs), [], []; start = base.off["data"][0]; pos = start
    for r, e in parts:
        blob, first, n, off, size = r.encs[e[3]], e[15], e[14], e[16], e[17]
        if blob not in encs: encs.append(blob)
        pos = ad.align(pos, 4096); mine = len(planes)
        for po, pb in r.planes[first:first + n]: assert off <= po and po + pb <= off + size; planes.append((pos + po - off, pb))
        entries.append((string(r, e[0]), string(r, e[1]), string(r, e[2]), encs.index(blob), *e[4:15], mine, pos, size, e[18], e[19])); pos += size
    data_end = pos; meta = [kv for kv in base.meta if not (drop_meta and drop_meta.search(base.s(kv[0]).decode()))]
    print(f"{len(base.meta) - len(meta)} metadata lines left out, {len(encs) - len(base.encs)} encodings added; writing {data_end / 1e9:.1f} GB", flush=True)
    tmp = out.with_suffix(".partial"); t0 = time.time()
    with open(tmp, "wb") as f:
        f.write(base.m[:start])
        for (r, e), t in zip(parts, entries):
            f.write(b"\0" * (t[16] - f.tell())); off, n, b = e[16], e[17], raw_of(r, e)
            if b is not None: f.write(b); continue
            f.flush()
            while n: k = os.sendfile(f.fileno(), r.f.fileno(), off, min(n, 1 << 30)); assert k > 0; off += k; n -= k
            f.seek(0, 2)
        assert f.tell() == data_end; new = dict(base.off); new["data"] = (start, data_end - start); pos = data_end
        for sec, blob, count in (("str", bytes(strings), len(strings)), ("meta", b"".join(ad.KV.pack(*kv) for kv in meta), len(meta)), ("dir", b"".join(ad.ENTRY.pack(*t) for t in entries), len(entries)),
                                 ("plane", b"".join(ad.PLANE.pack(*p) for p in planes), len(planes)), ("enc", b"".join(encs), len(encs))):
            o = ad.align(pos, 4096); f.write(b"\0" * (o - pos) + blob); new[sec] = (o, count); pos = o + len(blob)
        h = list(base.head); h[2] = pos; h[8:26] = [x for s in ad.SECTIONS for x in new[s]]
        f.flush(); os.fsync(f.fileno()); f.seek(0); f.write(ad.HEAD.pack(*h)); f.flush(); os.fsync(f.fileno()); os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
    print(f"written in {time.time() - t0:.0f} s, {pos} bytes; reading it back", flush=True)
    new, t0 = ad.Rad(tmp), time.time(); assert len(new.dir) == len(parts)
    for (r, e), t in zip(parts, new.dir):
        assert [new.s(x) for x in t[:3]] == [r.s(x) for x in e[:3]] and new.encs[t[3]] == r.encs[e[3]] and t[4:15] == e[4:15] and t[17] == e[17], new.s(t[0])
        assert [(a - t[16], n) for a, n in new.planes[t[15]:t[15] + t[14]]] == [(a - e[16], n) for a, n in r.planes[e[15]:e[15] + e[14]]]; o, b = 0, raw_of(r, e)
        if b is not None: assert os.pread(new.f.fileno(), e[17], t[16]) == b, f"{r.s(e[0])} differs"; continue
        while o < e[17]: k = min(1 << 26, e[17] - o); assert os.pread(new.f.fileno(), k, t[16] + o) == os.pread(r.f.fileno(), k, e[16] + o), f"{r.s(e[0])} differs"; o += k
    os.rename(tmp, out); print(f"every weight reads back right, {time.time() - t0:.0f} s: {out}")


if __name__ == "__main__": main()
