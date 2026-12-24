# changed.py OUT.json: which weights of the uncensored model differ from the regular one (the drafter, the same in both, left out): both IQ8R files were made with the same data-free recipe, so equal weights have equal bytes
import importlib.util, os, re, sys, json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
spec = importlib.util.spec_from_file_location("ad", "/home/nipuna/code/local-llm-benchmarks/benchmarks/qwen4-speed/add-drafter.py"); ad = importlib.util.module_from_spec(spec); spec.loader.exec_module(ad)
S = ad.Rad("/home/nipuna/radiance-models/iq8r/qwen4-35b-a3b-iq8r-df2.rad"); H = ad.Rad("/home/nipuna/radiance-models/huihui-qwen4-iq8r/huihui-qwen4-35b-a3b-iq8r-df2.rad")
hs = {H.s(e[0]).decode(): e for e in H.dir}; todo = [(S.s(e[0]).decode(), e) for e in S.dir if S.s(e[0]).decode() in hs and not S.s(e[0]).startswith(b"dflash.")]
def cmp(x):
    n, a = x; b = hs[n]; o = 0
    if a[4:14] != b[4:14] or a[17] != b[17] or S.encs[a[3]] != H.encs[b[3]]: return n, "layout"
    while o < a[17]:
        k = min(1 << 24, a[17] - o)
        if os.pread(S.f.fileno(), k, a[16] + o) != os.pread(H.f.fileno(), k, b[16] + o): return n, "bytes"
        o += k
    return n, ""
with ThreadPoolExecutor(4) as ex: res = list(ex.map(cmp, todo))
ch = [n for n, r in res if r]; g = Counter(re.sub(r"\.\d+", ".N", n) for n in ch); tot = Counter(re.sub(r"\.\d+", ".N", n) for n, _ in res)
print(len(res), "weights compared,", len(ch), "differ;", Counter(r for _, r in res)); [print("   ", k, v, "of", tot[k]) for k, v in sorted(g.items())]
print("layers:", sorted({int(m.group(1)) for n in ch if (m := re.match(r"blk\.(\d+)\.", n))})); json.dump(ch, open(sys.argv[1], "w"))
