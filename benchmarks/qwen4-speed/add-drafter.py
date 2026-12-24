#!/usr/bin/env python3
"""Adds the DFlash2 drafter of one Radiance container to another container of the same model, leaving every weight of the second as it is.

    add-drafter.py BASE.rad DONOR.rad OUT.rad       (--check: only say what would be added)

BASE is copied byte for byte; DONOR's `dflash.*` weights are written past its end and its `draft.*` metadata goes into a new set of tables
behind them, the layout rad-convert --in-place uses (abi/rad_format.h, core/format/radfile.cpp, Radiance 2.13.0). The header is written last.
Both files must agree on the model's own metadata. Afterwards `rad-convert --replace-draft OUT.rad --draft-model DIR` can put another drafter
of the same shape in its place. A container with both drafters drafts with DFlash2 (qwen4exp_fp8.cpp declares MTP only without it).
"""
import mmap, os, struct, sys
from pathlib import Path

HEAD = struct.Struct("<IIQ5Q18Q6Q")  # magic, version, file_bytes; 5 strings; 9 (offset, count) pairs; reserved
KV, ENTRY, PLANE = struct.Struct("<QIIQ"), struct.Struct("<3QII6q3iI3Q2Q"), struct.Struct("<QQ")
ENC = 24 + 24 + 8 + 8 * (24 + 8 + 16 + 16)  # sizeof(RadEncoding): two names, two counts, eight planes
SECTIONS = ("str", "meta", "dir", "plane", "enc", "vocab", "prof", "data", "aux")


class Rad:
    def __init__(self, path):
        self.f = open(path, "rb"); self.m = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ); self.size = len(self.m)
        h = HEAD.unpack_from(self.m, 0); assert h[0] == 0x31444152 and h[1] == 2, f"{path}: not a RAD2 container"
        self.head = h; self.off = {s: (h[8 + 2 * i], h[9 + 2 * i]) for i, s in enumerate(SECTIONS)}
        o, n = self.off["str"]; self.strings = self.m[o:o + n]
        o, n = self.off["meta"]; self.meta = [KV.unpack_from(self.m, o + i * KV.size) for i in range(n)]
        o, n = self.off["dir"]; self.dir = [ENTRY.unpack_from(self.m, o + i * ENTRY.size) for i in range(n)]
        o, n = self.off["plane"]; self.planes = [PLANE.unpack_from(self.m, o + i * PLANE.size) for i in range(n)]
        o, n = self.off["enc"]; self.encs = [self.m[o + i * ENC:o + (i + 1) * ENC] for i in range(n)]

    def s(self, off): return self.strings[off:self.strings.index(b"\0", off)]
    def value(self, kv): return (kv[1], self.s(kv[3]) if kv[1] == STR else kv[3])


def align(n, a): return (n + a - 1) // a * a


STR = None  # RAD_P_STR's number, read off a key that is always a string


def main():
    global STR
    check = "--check" in sys.argv; base_p, donor_p, *out_p = [a for a in sys.argv[1:] if a != "--check"]
    base, donor = Rad(base_p), Rad(donor_p)
    STR = next(kv[1] for kv in base.meta if base.s(kv[0]) == b"architectures")
    bm, dm = ({r.s(kv[0]): r.value(kv) for kv in r.meta} for r in (base, donor))
    differ = {k: (bm[k], dm[k]) for k in bm.keys() & dm.keys() if bm[k] != dm[k]}
    print("metadata both hold but not alike:", {k.decode(): v for k, v in differ.items()} or "none")
    names = {base.s(e[0]) for e in base.dir}; add = [e for e in donor.dir if donor.s(e[0]).startswith(b"dflash.")]
    assert add and not any(donor.s(e[0]) in names for e in add), "the donor has no DFlash2 drafter, or the base already has one"
    keys = [kv for kv in donor.meta if donor.s(kv[0]).startswith(b"draft.") and donor.s(kv[0]) not in bm]
    print(f"{len(add)} weights, {sum(e[17] for e in add) / 2**20:.1f} MiB, and {len(keys)} metadata lines to add to {len(base.dir)} weights")
    if check: return

    strings, known = bytearray(base.strings), {}
    def intern(b):  # noqa: E306
        if not b: return 0
        if b not in known: known[b] = len(strings); strings.extend(b + b"\0")
        return known[b]
    encs, planes, entries = list(base.encs), list(base.planes), []
    out = Path(out_p[0]); tmp = out.with_suffix(".partial"); assert not out.exists(), f"{out} exists"
    with open(tmp, "wb") as f:
        sent = 0
        while sent < base.size: sent += os.sendfile(f.fileno(), base.f.fileno(), sent, min(1 << 30, base.size - sent))
        f.seek(0, 2); pos = f.tell(); assert pos == base.size
        def pad(a):  # noqa: E306
            nonlocal pos
            n = align(pos, a) - pos; f.write(b"\0" * n); pos += n
        for e in add:
            name, quantizer, options, enc, rank = e[:5]; shape, (layer, expert, slot, n_planes, first, off, size) = e[5:11], e[11:18]
            blob = donor.encs[enc]
            if blob not in encs: encs.append(blob)
            pad(4096); start = pos; mine = len(planes)
            f.write(donor.m[off:off + size]); pos += size  # the planes keep their distances from the entry's start
            for po, pb in donor.planes[first:first + n_planes]:
                assert off <= po and po + pb <= off + size; planes.append((start + po - off, pb))
            entries.append(ENTRY.pack(intern(donor.s(name)), intern(donor.s(quantizer)), intern(donor.s(options)), encs.index(blob), rank, *shape,
                                      layer, expert, slot, n_planes, mine, start, size, 0, 0))
        data_end = pos; meta = b"".join(KV.pack(*kv) for kv in base.meta)
        for k, t, _, v in keys: meta += KV.pack(intern(donor.s(k)), t, 0, intern(donor.s(v)) if t == STR else v)
        o, n = base.off["dir"]; new = dict(base.off); new["data"] = (base.off["data"][0], data_end - base.off["data"][0])
        for sec, blob, count in (("str", bytes(strings), len(strings)), ("meta", meta, len(base.meta) + len(keys)),
                                 ("dir", base.m[o:o + n * ENTRY.size] + b"".join(entries), n + len(entries)),
                                 ("plane", b"".join(PLANE.pack(*p) for p in planes), len(planes)), ("enc", b"".join(encs), len(encs))):
            pad(4096); new[sec] = (pos, count); f.write(blob); pos += len(blob)
        h = list(base.head); h[2] = pos; h[8:26] = [x for s in SECTIONS for x in new[s]]
        f.flush(); os.fsync(f.fileno()); f.seek(0); f.write(HEAD.pack(*h)); f.flush(); os.fsync(f.fileno())
    os.rename(tmp, out); print(f"wrote {out}, {pos} bytes")


if __name__ == "__main__": main()
