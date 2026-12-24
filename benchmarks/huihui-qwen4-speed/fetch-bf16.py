#!/usr/bin/env python3
"""The BF16 experts of the regular model's 6-bit file (38, both matrices; the ones whose output dwarfs the others'), as the uncensored release has them: fetch-bf16.py OUTDIR

Only the ffn_down of those in layers 3 to 31 differs in the uncensored model. Each is read from Hugging Face with a range request (2 MiB), after the same matrix of the
regular release has been found equal, byte for byte, to what the 6-bit file holds: that shows the tensor's name, shape and order are right. Files: OUTDIR/<weight>.bin
"""
import importlib.util, json, struct, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

spec = importlib.util.spec_from_file_location("ad", Path(__file__).resolve().parents[1] / "qwen4-speed/add-drafter.py"); ad = importlib.util.module_from_spec(spec); spec.loader.exec_module(ad)
REG = "/mnt/fast/radiance-models/qwen4/qwen4-35b-a3b-iq6r-mtp-ple8.rad"; REPOS = {"regular": "Qwen/Qwen4-35B-A3B", "uncensored": "huihui-ai/Huihui-Qwen4-35B-A3B-abliterated"}


def get(repo, path, a=None, b=None):
    r = urllib.request.Request(f"https://huggingface.co/{repo}/resolve/main/{path}", headers={"User-Agent": "curl/8", **({} if a is None else {"Range": f"bytes={a}-{b - 1}"})})
    d = urllib.request.urlopen(r, timeout=120).read(); assert a is None or len(d) == b - a, (path, len(d)); return d


class Release:
    def __init__(self, repo): self.repo, self.map, self.heads = repo, json.loads(get(repo, "model.safetensors.index.json"))["weight_map"], {}
    def head(self, shard):
        if shard not in self.heads: n = struct.unpack("<Q", get(self.repo, shard, 0, 8))[0]; self.heads[shard] = (8 + n, json.loads(get(self.repo, shard, 8, 8 + n)))
        return self.heads[shard]
    def expert(self, name, x):
        """expert x of a layer's stacked tensor [experts, rows, columns]"""
        base, h = self.head(self.map[name]); t = h[name]; a, b = t["data_offsets"]; n = (b - a) // t["shape"][0]
        return t["dtype"], t["shape"], get(self.repo, self.map[name], base + a + x * n, base + a + (x + 1) * n)


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); rad = ad.Rad(REG); rel = {k: Release(v) for k, v in REPOS.items()}
    src = lambda l: f"model.language_model.layers.{l}.mlp.experts.down_proj"  # noqa: E731
    todo = [(rad.s(e[0]).decode(), e) for e in rad.dir if e[12] == -1 and "ffn_down_exps" in rad.s(e[0]).decode()]; print(len(todo), "BF16 experts in the 6-bit file")
    def one(x):
        n, e = x; _, l, _, x_, _ = n.split("."); dt, sh, have = rel["regular"].expert(src(l), int(x_)); dt2, sh2, new = rel["uncensored"].expert(src(l), int(x_))
        assert dt == dt2 == "BF16" and sh == sh2 == [256, 2048, 512], (n, dt, sh, sh2); assert have == rad.m[e[16]:e[16] + e[17]], f"{n}: the regular release differs from the 6-bit file"
        if new != have: (out / f"{n}.bin").write_bytes(new)
        return int(l), int(x_), new != have
    for r in rel.values():
        for n, _ in todo: r.head(r.map[src(n.split(".")[1])])  # the shards' headers first, one after the other
    with ThreadPoolExecutor(6) as ex: res = sorted(ex.map(one, todo))
    print("all of them equal the regular release; changed in the uncensored one:", [(l, x) for l, x, c in res if c], "unchanged:", [(l, x) for l, x, c in res if not c])


if __name__ == "__main__": main()
