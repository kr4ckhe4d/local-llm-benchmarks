#!/usr/bin/env python3
"""Lets a new Qwen4 container use the n-gram table that is already on the NVMe: link-table.py CONTAINER [SAME_TABLE_AS]

Radiance keeps a copy of the 19 GiB table in /mnt/fast/radiance-ngram, named after the container's path, size, time and the table's place in it
(core/format/table_share.cpp, table_share_id). A container whose table holds the same bytes gets a hard link to the copy under its own name, so it
costs no space and no refill. 64 samples of 1 MiB are compared first. The copies belong to root (the container writes them), so docker makes the link.
"""
import os, struct, subprocess, sys

DIR = "/mnt/fast/radiance-ngram"; HAVE = os.path.expanduser("~/radiance-models/iq6r/qwen4-35b-a3b-iq6r-mtp-ple8.rad"); IMG = "stilldeadcode/radiance:2.13.0"


def fnv(data, h):
    for b in data: h = ((h ^ b) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return h


def table(p):
    p = os.path.realpath(p); st = os.stat(p); d = os.path.dirname(p)
    out = subprocess.run(["docker", "run", "--rm", "--entrypoint", "rad-info", "-v", f"{d}:{d}:ro", IMG, "--planes", "blk.*.ple_ngram.weight", p], capture_output=True, text=True).stdout
    off, n = max((tuple(map(int, l.split()[:2])) for l in out.splitlines() if "ple_ngram" in l), key=lambda x: x[1])
    h = fnv(struct.pack("<5q", st.st_size, st.st_mtime_ns // 10**9, st.st_mtime_ns % 10**9, off, n), fnv(p.encode(), 0xcbf29ce484222325))
    return p, off, n, f"ngram-{h:016x}.bin"


new, have = table(sys.argv[1]), table(sys.argv[2] if len(sys.argv) > 2 else HAVE)
assert new[2] == have[2], f"the tables differ in size: {new[2]} and {have[2]}"
assert os.path.exists(f"{DIR}/{have[3]}"), f"no copy named {have[3]}"
if os.path.exists(f"{DIR}/{new[3]}"): sys.exit(f"{new[3]} is there already")
with open(new[0], "rb") as a, open(f"{DIR}/{have[3]}", "rb") as b:
    for k in range(64):
        o = (new[2] - (1 << 20)) * k // 63; a.seek(new[1] + o); b.seek(o); assert a.read(1 << 20) == b.read(1 << 20), f"the tables differ at {o}"
subprocess.run(["docker", "run", "--rm", "-u", "0:0", "--entrypoint", "sh", "-v", f"{DIR}:/t", IMG, "-c", f"ln /t/{have[3]} /t/{new[3]}"], check=True)
print("linked", new[3], "->", have[3])
