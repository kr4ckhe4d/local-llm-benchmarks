#!/usr/bin/env python3
"""Rebuild a Hugging Face-layout BF16 checkpoint of Muse Glimmer 1.5 from a llama.cpp GGUF of it, so Radiance's
rad-convert (which reads HF checkpoints; its GGUF path has no muse-glimmer mapping) can convert it.

Text weights come from the GGUF (dequantized), with llama.cpp's conversion undone (conversion/muse_glimmer.py):
  - the four per-layer norms ("*layernorm.weight") had +1 added: subtract it;
  - q_proj / k_proj were un-permuted to interleaved rope: permute back to transformers' rotate_half layout;
  - the synthesized attn_q_norm / attn_k_norm (qk_scale_factor folded into a norm) are dropped.
Vision tensors (model.vision_*) are copied from Meta's BF16 shard, which the GGUF release says is unchanged.

Usage: gguf2hf.py GGUF META_DIR OUT_DIR [--check]
  META_DIR: Meta's config/tokenizer files + model.safetensors.index.json + the shard(s) holding vision tensors.
  --check: compare every GGUF-derived tensor that META_DIR's shards also hold (report max/rel error) and exit.
Needs PYTHONPATH=~/llama.cpp/gguf-py and numpy.
"""
import json, os, shutil, struct, sys
import numpy as np
import gguf
from gguf.quants import dequantize

N_LAYER, N_HEAD, N_HEAD_KV = 52, 32, 2


def bf16_bytes(a: np.ndarray) -> bytes:
    a = np.ascontiguousarray(a, dtype=np.float32)
    u = a.view(np.uint32)
    r = ((u >> 16) & 1) + 0x7FFF  # round to nearest even
    return ((u + r) >> 16).astype(np.uint16).tobytes()


def bf16_to_f32(buf: bytes, shape) -> np.ndarray:
    u = np.frombuffer(buf, dtype=np.uint16).astype(np.uint32) << 16
    return u.view(np.float32).reshape(shape)


def read_safetensors_header(path):
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        return json.loads(f.read(n)), 8 + n


def load_st_tensor(path, hdr, off, name):
    info = hdr[name]
    a, b = info["data_offsets"]
    with open(path, "rb") as f:
        f.seek(off + a)
        buf = f.read(b - a)
    assert info["dtype"] == "BF16", info["dtype"]
    return buf, info["shape"]


def permute_for_rope(w: np.ndarray, n_heads: int) -> np.ndarray:
    """Inverse of llama.cpp's _unpermute_for_rope: (h, d/2, 2, in) -> (h, 2, d/2, in)."""
    d1, d2 = w.shape
    return w.reshape(n_heads, d1 // n_heads // 2, 2, d2).transpose(0, 2, 1, 3).reshape(d1, d2)


def hf_text_names():
    names = ["lm_head.weight", "model.language_model.embed_tokens.weight", "model.language_model.norm.weight"]
    per = ["input_layernorm", "post_attention_layernorm", "pre_feedforward_layernorm", "post_feedforward_layernorm",
           "mlp.down_proj", "mlp.gate_proj", "mlp.up_proj", "self_attn.gate_proj", "self_attn.k_proj",
           "self_attn.o_proj", "self_attn.q_proj", "self_attn.v_proj"]
    for l in range(N_LAYER):
        names += [f"model.language_model.layers.{l}.{p}.weight" for p in per]
    return names


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    check = "--check" in sys.argv
    gguf_path, meta, out = args
    tmap = gguf.TensorNameMap(gguf.MODEL_ARCH.MUSE_GLIMMER, N_LAYER)
    rd = gguf.GGUFReader(gguf_path)
    gt = {t.name: t for t in rd.tensors}
    idx = json.load(open(os.path.join(meta, "model.safetensors.index.json")))["weight_map"]

    def from_gguf(hf):
        short = hf.replace("language_model.", "")
        g = tmap.get_name(short.rsplit(".", 1)[0])
        assert g, hf
        t = gt[g + ".weight"]
        w = dequantize(t.data, t.tensor_type).astype(np.float32)
        dims = [int(x) for x in t.shape]
        while len(dims) > 1 and dims[-1] == 1:
            dims.pop()
        w = w.reshape(tuple(reversed(dims)))
        if hf.endswith("layernorm.weight"):
            w = w - 1.0
        if ".self_attn.q_proj." in hf:
            w = permute_for_rope(w, N_HEAD)
        elif ".self_attn.k_proj." in hf:
            w = permute_for_rope(w, N_HEAD_KV)
        return w

    names = hf_text_names()
    extra = set(gt) - {tmap.get_name(n.replace("language_model.", "").rsplit(".", 1)[0]) + ".weight" for n in names}
    extra = {e for e in extra if not (e.endswith("attn_q_norm.weight") or e.endswith("attn_k_norm.weight"))}
    if extra:
        sys.exit(f"GGUF tensors not accounted for: {sorted(extra)[:10]}")
    if set(names) != {k for k in idx if not k.startswith("model.vision")}:
        sys.exit("text tensor list differs from Meta's index")

    if check:
        shards = {}
        for n in names:
            p = os.path.join(meta, idx[n])
            if not os.path.exists(p):
                continue
            if p not in shards:
                shards[p] = read_safetensors_header(p)
            hdr, off = shards[p]
            buf, shape = load_st_tensor(p, hdr, off, n)
            ref = bf16_to_f32(buf, shape)
            w = from_gguf(n)
            assert list(w.shape) == list(shape), (n, w.shape, shape)
            d = np.abs(w - ref)
            print(f"{n:70s} max {d.max():.3e}  rel-rms {np.sqrt((d**2).mean() / max((ref**2).mean(), 1e-30)):.3e}")
        return

    os.makedirs(out, exist_ok=True)
    for f in ["config.json", "generation_config.json", "chat_template.jinja", "processor_config.json",
              "tokenizer.json", "tokenizer_config.json"]:
        shutil.copy(os.path.join(meta, f), out)

    # vision tensors straight from Meta's shard(s), as stored
    vis = sorted(k for k in idx if k.startswith("model.vision"))
    plan = [("vision", vis)] + [(f"text{i}", names[i:i + 40]) for i in range(0, len(names), 40)]
    weight_map, total = {}, 0
    for si, (tag, group) in enumerate(plan):
        fname = f"model-{si + 1:05d}-of-{len(plan):05d}.safetensors"
        hdr, blobs, pos = {}, [], 0
        shards = {}
        for n in group:
            if tag == "vision":
                p = os.path.join(meta, idx[n])
                if p not in shards:
                    shards[p] = read_safetensors_header(p)
                h, off = shards[p]
                buf, shape = load_st_tensor(p, h, off, n)
            else:
                w = from_gguf(n)
                buf, shape = bf16_bytes(w), list(w.shape)
            hdr[n] = {"dtype": "BF16", "shape": shape, "data_offsets": [pos, pos + len(buf)]}
            blobs.append(buf)
            pos += len(buf)
            weight_map[n] = fname
        hj = json.dumps(hdr, separators=(",", ":")).encode()
        hj += b" " * (-len(hj) % 8)
        with open(os.path.join(out, fname), "wb") as f:
            f.write(struct.pack("<Q", len(hj)))
            f.write(hj)
            for b in blobs:
                f.write(b)
        total += pos
        print(f"{fname}: {len(group)} tensors, {pos / 2**30:.2f} GiB", flush=True)
    json.dump({"metadata": {"total_size": total}, "weight_map": weight_map},
              open(os.path.join(out, "model.safetensors.index.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
