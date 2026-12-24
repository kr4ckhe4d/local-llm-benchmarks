#!/usr/bin/env python3
"""same-donor.py NEW.rad DONOR.rad REGEX: are NEW's weights that REGEX matches the same bytes as DONOR's? (build.sh took them from a copy of DONOR's weights at first.)"""
import importlib.util, os, re, sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("ad", Path(__file__).resolve().parents[1] / "qwen4-speed/add-drafter.py"); ad = importlib.util.module_from_spec(spec); spec.loader.exec_module(ad)
a, b, rx = ad.Rad(sys.argv[1]), ad.Rad(sys.argv[2]), re.compile(sys.argv[3]); of = {b.s(e[0]): e for e in b.dir}; n = size = other = 0
for e in a.dir:
    if not rx.search(a.s(e[0]).decode()): continue
    d = of[a.s(e[0])]
    if a.encs[e[3]] != b.encs[d[3]] or e[17] != d[17]: other += 1; continue  # an expert kept at BF16
    assert all(os.pread(a.f.fileno(), min(1 << 26, e[17] - o), e[16] + o) == os.pread(b.f.fileno(), min(1 << 26, e[17] - o), d[16] + o) for o in range(0, e[17], 1 << 26)), a.s(e[0])
    n += 1; size += e[17]
print(f"{n} weights, {size / 1e9:.1f} GB: the same bytes; {other} in another format")
