# Radiance vs llama.cpp: Gemma 4 12B on one R9700

2026-12-11. No one publishes a Gemma 4 12B `.rad`, but Radiance ships recipes for it, so two were built here from
Google's release ([google/gemma-4-12B-it](https://huggingface.co/google/gemma-4-12B-it) with its assistant draft model
[google/gemma-4-12B-it-assistant](https://huggingface.co/google/gemma-4-12B-it-assistant), sha256 checked) with the
image's `rad-convert` (Radiance 2.8.0):

- **int8** (`gemma4-12b-i8g`, 13.8 GiB): every trunk linear int8 with a bf16 scale per 128 columns, served at
  i8a8, the lm_heads int8; data-free round-to-nearest, about 4 minutes on the CPU. Mean weight error 0.7%.
- **BF16** (`gemma4-12b-bf16`, 24.9 GiB): the release as is, a control for what the engine alone changes.

Both carry the vision and audio embedders and the assistant drafter. Against them, the router's llama.cpp preset
`gemma4-12B-bf16-vision-256k` (ggml-org BF16 + BF16 MTP head). Scripts and output:
[benchmarks/gemma4-12b-radiance](benchmarks/gemma4-12b-radiance/) (`convert.sh`, `compare.sh`, `all.sh`).

## Speed

All on the Radeon AI PRO R9700 alone, 256K context, f16/bf16 KV, greedy, thinking off, timed from the client
([engine-bench.py](benchmarks/radiance-q6/engine-bench.py)). Depth = decode after a prompt of that length.

| test | llama.cpp BF16 + MTP | Radiance BF16 + drafter | Radiance int8 + drafter | Radiance int8, no drafter |
|---|---:|---:|---:|---:|
| decode (tok/s) | 41.5 | 57.8 | **111.9** | 46.1 |
| prefill ~7K (tok/s) | 398 | 3,518 | **5,192** | 5,140 |
| prefill ~60K (tok/s) | 333 | 2,431 | **3,111** | 3,102 |
| decode at ~7K / ~58K | 36.1 / 33.0 | 53.1 / 47.5 | **91.5 / 74.5** | 44.4 / 41.2 |
| 1 / 2 / 4 streams, total | 40 / 71 / 98 | 58 / 111 / 165 | **113 / 211 / 308** | 46 / 91 / 175 |

- **At the same precision Radiance decodes 1.4x faster and prefills 7-9x faster.** A ~60K prompt takes 25 s instead
  of 3 minutes.
- **int8 doubles decode again** (111.9 against 57.8): half the bytes a token, and the drafter's acceptance is the same.
  Against the llama.cpp preset that is 2.7x decode, 13x prefill at 7K and 3.1x four-stream throughput.
- **The drafter is worth 2.4x** on int8 (111.9 against 46.1 without it).
- **Memory:** Radiance takes the card's VRAM up to its headroom (31.6 of 32.6 GB, the rest is KV) and locks 5.7 GiB
  of RAM; llama.cpp used 29.2 GB.

## Quality

[chat-kld.py](benchmarks/chat-kld.py), the usual 32 chat prompts: the BF16 GGUF on llama.cpp answers greedily (thinking
off, 160 tokens max) and both `.rad` files are teacher-forced along those answers, top-20 (Radiance serves at most 20).

| against llama.cpp BF16 | mean KLD | median | 99% | same top token |
|---|---:|---:|---:|---:|
| Radiance BF16 (engine floor) | 0.00072 ± 0.00004 | 0.000001 | 0.013 | 99.40% |
| Radiance int8 | 0.00534 ± 0.00030 | 0.000005 | 0.085 | 98.40% |

- **The engine itself changes almost nothing** (0.0007: different kernels, same weights).
- **int8 costs about 0.0046 on top**, small: for scale, Google's QAT Q4_0 scored 0.054 and llama.cpp Q8_0 0.0022 in
  the [quants comparison](gemma-4-12b-quants.md) (top-100 there, so not exactly the same scale). Q8_0's scale per 32
  weights against int8's per 128 is the likely reason it drifts less.

## Both cards

2026-12-12, Radiance 2.9.0: the int8 file at `tp: 2` (`tp-wire: exact`) over the RX 9070 XT and the R9700, the same
256K, bf16 KV and 4 sequences ([run-speed-tp2](benchmarks/gemma4-12b-radiance/run-speed-tp2/), arm `rad-i8g-tp2`).
The router's preset runs this way since that day.

| int8, drafter on | R9700 alone (2.8) | both cards (2.9) |
|---|---:|---:|
| decode, 4 prompts x 2 (tok/s) | 111.9 | 195.7 |
| prefill ~2K / ~7K (tok/s) | 5,449 / 5,191 | 8,434 / 8,019 |
| prefill ~30K / ~60K (tok/s) | 4,069 / 3,111 | 6,620 / 5,341 |
| decode after ~2K / ~30K / ~60K | 87.7 / 84.4 / 74.5 | 150.9 / 139.3 / 133.1 |
| 1 / 2 / 4 streams, total (tok/s) | 113.4 / 211.0 / 308.1 | 193.8 / 383.4 / 565.9 |
| VRAM | 31.6 GB | 14.7 + 15.3 GB |
| KV cache (bf16) | 17.3 GiB, 3.9 full 256K sessions | 6.8 GiB a card, 1.6 sessions |

- **1.7x the decode and 1.5-1.7x the prefill.** Through the router it decodes 195.7 tok/s and answers text and
  images.
- **The cost is KV room:** Radiance gives each card the same share, so the 16 GB card sets the cache. One full
  256K session still fits, or four of ~105K at once; only several very long sessions together would queue.
- Unlike Qwen3.8-27B, whose larger KV cache leaves the 16 GB card room for only ~25K tokens
  ([radiance-qwen38-27b.md](radiance-qwen38-27b.md)), Gemma's mostly sliding-window attention keeps the full context.

## Trade-offs

- int8 on Radiance is the fastest way to run this model here by a wide margin, at a drift that is still small.
- **In the router since 2026-12-11** as `gemma4-12B-radiance-i8g-256k` ([radiance/gemma4-12b-i8g.yaml](radiance/gemma4-12b-i8g.yaml),
  started by radiance-child.py like the Qwen4 IQ6R; loads in ~30 s, switches with the Qwen4 preset both ways). The
  llama.cpp BF16 preset and its files were deleted; its name routes to the Radiance preset. Checked through the router:
  thinking is on by default (`reasoning_effort: none` or `enable_thinking: false` turns it off) and an image is
  described correctly.
- Radiance 2.9.0 was released on 2026-12-10; these runs are on 2.8.0.
