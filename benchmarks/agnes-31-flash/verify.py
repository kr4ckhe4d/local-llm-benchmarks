#!/usr/bin/env python3
"""Every file of the download against the sha256 Hugging Face lists for it: verify.py REPO DIR"""
import hashlib, json, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
repo, d = sys.argv[1:]; L = [s for s in json.load(urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}?blobs=true"))["siblings"] if s.get("lfs")]
def one(s):
    h = hashlib.sha256()
    with open(os.path.join(d, s["rfilename"]), "rb") as f:
        while b := f.read(1 << 24): h.update(b)
    return s["rfilename"], h.hexdigest() == s["lfs"]["sha256"]
with ThreadPoolExecutor(4) as p: R = list(p.map(one, L))
bad = [f for f, ok in R if not ok]; print(len(R), "files checked, bad:", bad or "none"); sys.exit(bool(bad))
