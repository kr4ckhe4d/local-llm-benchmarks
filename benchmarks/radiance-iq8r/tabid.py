# Radiance n-gram table copy ids (core/format/table_share.cpp table_share_id) for the IQ6R and IQ8R containers, and a 64-sample byte comparison of the IQ8R table with the IQ6R copy on the NVMe.
import os, struct, sys, hashlib
def fnv(data, h):
    for b in data: h = ((h ^ b) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return h
def tid(path, foff, n):
    p = os.path.realpath(path); st = os.stat(p)
    h = fnv(p.encode(), 0xcbf29ce484222325)
    h = fnv(struct.pack("<5q", st.st_size, st.st_mtime_ns // 10**9, st.st_mtime_ns % 10**9, foff, n), h)
    return f"{h:016x}"
M = os.path.expanduser("~/radiance-models")
a = (f"{M}/iq6r/qwen4-35b-a3b-iq6r-mtp-ple8.rad", 65671168); b = (f"{M}/iq8r/qwen4-35b-a3b-iq8r-df2.rad", 47583232)
N = 20480458752
print("iq6r id", tid(a[0], a[1], N), "(existing file dceec6cb6e7fa0a0)"); print("iq8r id", tid(b[0], b[1], N))
cp = "/mnt/fast/radiance-ngram/ngram-dceec6cb6e7fa0a0.bin"
same = True
with open(b[0], "rb") as fb, open(cp, "rb") as fc:
    for k in range(64):
        off = (N - (1 << 20)) * k // 63
        fb.seek(b[1] + off); fc.seek(off)
        if fb.read(1 << 20) != fc.read(1 << 20): same = False; print("differs at", off); break
print("64 x 1 MiB samples identical:", same)
