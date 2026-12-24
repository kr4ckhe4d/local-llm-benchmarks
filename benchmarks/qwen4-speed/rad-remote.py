#!/usr/bin/env python3
"""Lists what a Radiance container on Hugging Face holds without downloading it: rad-remote.py REPO FILE HEAD.bin [OURS.rad]
Fetches the header and the tables behind it with range requests (kept in HEAD.bin, a sparse file as long as the container), then prints the weights by kind.
With OURS.rad, compares names, shapes and encodings."""
import collections, importlib.util, os, re, struct, sys, urllib.request
from pathlib import Path

spec = importlib.util.spec_from_file_location("ad", Path(__file__).with_name("add-drafter.py")); ad = importlib.util.module_from_spec(spec); spec.loader.exec_module(ad)


def fetch(url, a, b):
    r = urllib.request.Request(url, headers={"Range": f"bytes={a}-{b - 1}", "User-Agent": "curl/8"}); d = urllib.request.urlopen(r, timeout=60).read(); assert len(d) == b - a, (len(d), b - a); return d


def main():
    repo, name, out, *ours = sys.argv[1:]; url = f"https://huggingface.co/{repo}/resolve/main/{name}"
    if not os.path.exists(out):
        h = fetch(url, 0, ad.HEAD.size); head = ad.HEAD.unpack(h); size = head[2]
        with open(out + ".part", "wb") as f:
            f.truncate(size); f.write(h)
            for i, s in enumerate(ad.SECTIONS):
                o, n = head[8 + 2 * i], head[9 + 2 * i]; w = {"str": 1, "meta": ad.KV.size, "dir": ad.ENTRY.size, "plane": ad.PLANE.size, "enc": ad.ENC}.get(s)
                print(f"{s}: offset {o}, count {n}", f"-> {n * w / 2**20:.1f} MiB" if w else "")
                if w and n: f.seek(o); f.write(fetch(url, o, o + n * w))
        os.rename(out + ".part", out)
    show(ad.Rad(out), ad.Rad(ours[0]) if ours else None)


def kind(n): return re.sub(r"\.\d+\.", ".*.", re.sub(r"_exps\.\d+", "_exps.*", n))


def show(r, o):
    def table(x):
        t = collections.OrderedDict()
        for e in x.dir:
            n = x.s(e[0]).decode(); b = x.encs[e[3]]; q = b[:24].split(b"\0")[0].decode() + "/" + b[24:48].split(b"\0")[0].decode()
            k = (kind(n), q, x.s(e[1]).decode()[:6], tuple(e[5:11])); c = t.setdefault(k, [0, 0]); c[0] += 1; c[1] += e[17]
        return t
    for label, x in (("remote", r), ("ours", o)):
        if x is None: continue
        print(f"== {label}: {x.size / 1e9:.1f} GB, {len(x.dir)} weights, {len(x.meta)} metadata lines, {len(x.encs)} encodings")
        for (k, a, b, sh), (n, by) in table(x).items(): print(f"{n:6} x {k:44} {a:26} {b:6} {str(tuple(s for s in sh if s)):24} {by / 2**20:10.1f} MiB")


if __name__ == "__main__": main()
