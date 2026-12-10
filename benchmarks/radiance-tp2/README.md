# Radiance IQ6R on one card against both cards

`tp2.sh` runs Radiance 2.8 (`stilldeadcode/radiance:latest`) with Qwen4-35B-A3B IQ6R in the router's config
(128K, bf16 KV, n-gram table read from disk, vision encoder in RAM, MTP up to 6 adaptive) on the R9700 alone and
tensor parallel over the RX 9070 XT and the R9700, then `../radiance-q6/engine-bench.py` (decode, prefill and
decode at ~8K/~30K, 1/2/4 streams). Arms are lines in `ARMS`: `name gpus tp expert-split [key=value,...]`.

- `run-20261210-1810/`: one card (`tp1`), and three `tp: 2` arms that Radiance refused (out of VRAM on the 16 GB
  card; `expert-split` does nothing for Qwen4).
- `run-20261210-1814-pool/`: `tp: 2` with `host-pool-mib: 7168` (the 64K arm there failed on a script bug).
- `run-20261210-1816-pool2/`: `host-pool-mib: 6656` at 128K and `5120` at 64K.

Results and discussion: [radiance-qwen4.md, "Both cards"](../../radiance-qwen4.md#both-cards).
