# Qwen4-35B-A3B on Radiance past 128K: 512K and 1M

Measured 2026-12-12. Question: can anything on this PC practically use a context far past 128K?

*Update 2026-12-18: with 128 GB of RAM, 1M is a router preset too, `qwen4-35B-A3B-radiance-iq6r-1m`; re-measured with the
same numbers, and KV streaming from RAM tried and dropped: [radiance-128gb-ram.md](radiance-128gb-ram.md).*

**Answer: Qwen4-35B-A3B (the router's Radiance IQ6R) can. 512K is now a router preset,
`qwen4-35B-A3B-radiance-iq6r-512k` (aliases `qwen4-512k`, `qwen4-35b-a3b-512k`), and 1M loads and answers too, with
too little RAM to spare to make it a preset.** Needle recall was 5/5 at every size from 128K to 1,000,377 tokens. A
~500K prompt prefills in about a minute and then decodes at ~270 tok/s; a 1M prompt takes 3 min 48 s and decodes at
~85 tok/s.

Why only this model: it is the only one on the router trained to 1M tokens (Qwen4's native context is 1,048,576),
and its attention is cheap to keep. 30 of its 40 layers are linear attention with a fixed-size state; the other 10 keep
KV for 2 heads x 256, and their sparse attention reads at most 2,048 selected tokens a step
([qwen4-35B-A3B.md](qwen4-35B-A3B.md)). Qwen3.8-27B and Gemma 4 12B stop at ~256K trained and Bonsai at 128K;
Qwen3.8-27B would also need ~34 KiB of KV a token. Nemotron-3-Nano, which reached 1M here in August, is deleted.
The llama.cpp Qwen4 GGUF is deleted too, and its fit table extrapolates to ~57 GB at 1M.

## Setup

[benchmarks/radiance-long/](benchmarks/radiance-long/): `run.sh` starts Radiance 2.9.0 with the router preset's
config ([radiance/qwen4-35B-A3B-iq6r.yaml](radiance/qwen4-35B-A3B-iq6r.yaml): both cards, tensor parallel, n-gram
table read from the NVMe, vision encoder in RAM, MTP up to 6, E4M3 hyper-connection weights) and changes only
`max-model-len`, `kv-cache-dtype` and `host-pool-mib`. `needle.py` builds a wikitext-2 haystack of the target size,
plants five facts ("NOTE: the shard count for the sessions table is 312 shards.") at 5, 25, 50, 75 and 95% depth,
and asks for all five in one request (greedy, thinking off). Prefill = time to the first token of that answer. A
second request sends the same prompt asking for a 300-word summary, 400 tokens: decode speed at that depth, and the
time to its first token shows the prefix being reused. One run per point.

## What it takes to fit

The 16 GB RX 9070 XT sets the limit. Radiance gives each card's KV cache what the experts leave, and the experts that
no longer fit live in the pinned host pool and cross PCIe. A preset with too small a pool stops at startup
("one --max-model-len sequence's cache leaves the experts 7.77 GiB, short of the 8.05 GiB the pinned host pool cannot
hold"). `host-pool-mib` is split between the two ranks, so each card's shortfall has to be added twice.

| window | KV | KV a card (one full session) | host-pool-mib | locked RAM | RAM left |
|---|---|---|---|---|---|
| 128K (router preset) | bf16 | 2.78 GiB (1.7 sessions) | 6656 | 9.4 GiB | 15.6 GiB |
| **512K (new preset)** | **i8** | **3.59 GiB (1.1)** | **8704** | **11.5 GiB** | **14.7 GiB** |
| 512K | bf16 | 6.34 GiB (1.0) | 14336 | 17.0 GiB | 9.2 GiB |
| 1M | i8 | 6.70 GiB (1.0) | 17408 | 20.2 GiB | 6.0 GiB |

The smaller pools tried first (6656 for all three, then 7680 / 10496 / 11904) all stopped with that message:
`run-20261212-fit*/`.

## Results

[run-20261212-needle/](benchmarks/radiance-long/run-20261212-needle/)

| window, KV | prompt tokens | prefill | prefill tok/s | recall | decode at that depth | summary first token |
|---|---|---|---|---|---|---|
| 512K, i8 | 131,424 | 11.0 s | 11,930 | 5/5 | 348 tok/s | 0.2 s |
| 512K, i8 | 258,717 | 23.3 s | 11,096 | 5/5 | 289 | 0.3 s |
| 512K, i8 | 397,138 | 43.7 s | 9,089 | 5/5 | 263 | 0.4 s |
| 512K, i8 | 498,681 | 58.9 s | 8,460 | 5/5 | 271 | 0.3 s |
| 512K, bf16 | 131,424 | 11.9 s | 11,059 | 5/5 | 308 | 0.2 s |
| 512K, bf16 | 258,717 | 26.8 s | 9,653 | 5/5 | 215 | 3.3 s |
| 512K, bf16 | 397,138 | 58.8 s | 6,758 | 5/5 | 191 | 2.5 s |
| 512K, bf16 | 498,681 | 76.0 s | 6,558 | 5/5 | 196 | 4.3 s |
| 1M, i8 | 258,475 | 23.5 s | 11,001 | 5/5 | 290 | 1.6 s |
| 1M, i8 | 517,749 | 69.4 s | 7,455 | 5/5 | 136 | 1.7 s |
| 1M, i8 | 778,518 | 162.3 s | 4,796 | 5/5 | 101 | 0.3 s |
| 1M, i8 | 1,000,377 | 228.5 s | 4,379 | 5/5 | 85 | 0.6 s |

Through the router with the new preset (`qwen4-512k`, [run-20261212-router/](benchmarks/radiance-long/run-20261212-router/)):
258,475 tokens in 23.3 s, decode 313 tok/s; 493,452 tokens in 52.8 s, decode 263 tok/s; recall 5/5 both; 14.1 GiB
of RAM available while loaded.

What the numbers say:

- **i8 KV is faster than bf16 here, at every depth**, and recalled the same. bf16 leaves the experts less VRAM, so
  more of each step's experts come over PCIe from the host pool (bf16 at 512K holds 2.8 GiB more KV a card).
- **Decode holds up with depth up to 512K in the 512K preset** (348 -> 271 tok/s), because the sparse attention reads
  a fixed 2,048 tokens a step; only its indexer grows with context.
- **The 1M window slows everything past 256K.** At ~500K it decodes at half the 512K preset's speed (136 vs 271) and
  prefills slower (69 vs 59 s) at the same depth: with a 1M window the experts keep 3.5 GiB of VRAM a card instead
  of 7.8, so far more of them stream from host RAM. At 256K the two match.
- Prefill falls from ~12K to ~8.5K tok/s by 500K and ~4.4K by 1M. The second request on the same prompt starts in
  under 2 s on the i8 configs (the prefix, including the linear-attention state checkpoints, is reused), so a long
  document read once can be asked about repeatedly without paying the prefill again, as long as it stays in the cache.

## Limits of this test

- **Recall of planted facts is the easy case.** Each fact is a `NOTE:` line in encyclopedia text, asked for by its
  exact subject. It shows the window works end to end; it does not show the model reasons well over 500K tokens.
- **i8 KV quality is not measured against bf16** beyond this recall test (no KLD run). The 128K preset stays bf16.
- One run per point; decode at depth moves with how well MTP drafts each summary.
- The 1M config leaves ~5.5 GiB of RAM free while loaded; a browser or a second job could push the PC into the
  MemAvailable watchdog. That is why it is not a preset. To run it by hand:
  `ARMS="1m-i8 1048576 i8 17408" MODE=needle benchmarks/radiance-long/run.sh` (stops the router, restarts it after).
