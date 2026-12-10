# Radiance vs llama.cpp: Qwen4-35B-A3B at ~6 bits on one R9700

Radiance ([codeberg StillDeadcode/radiance](https://codeberg.org/StillDeadcode/radiance)) is an inference engine built
only for RDNA4 cards. It does not read GGUF: models come as its own `.rad` containers, quantised with its own
formats. On 2026-12-10 it served Qwen4-35B-A3B at ~6 bits on the R9700 alone at **1.65x the llama.cpp fork's decode
speed, about 3x its prefill, and 2.2x its 4-stream throughput**, against the [UD-Q6_K_XL](qwen4-35B-A3B.md) GGUF
the router serves. Evidence: [benchmarks/radiance-q6/](benchmarks/radiance-q6/).

## Setup

Both engines on the Radeon AI PRO R9700 alone (ROCm device 1), 80K context, timed from the client over the OpenAI
chat API by the same script ([engine-bench.py](benchmarks/radiance-q6/engine-bench.py)), greedy, thinking off.
[compare.sh](benchmarks/radiance-q6/compare.sh) stops the router, runs every arm and starts the router again.

| | llama.cpp | Radiance |
|---|---|---|
| Build | the fork's router build, `eb30917a3` | 2.8.0 (Docker `stilldeadcode/radiance:latest`, built 2026-12-09) |
| Model | Unsloth [UD-Q6_K_XL](benchmarks/qwen4-35B-A3B-UD-Q6_K_XL/), 30.5 GB | gostar77 [`qwen4-35b-a3b-iq6r-mtp-ple8.rad`](https://huggingface.co/gostar77/qwen4-35b-a3b-iq6r-radiance), 48.4 GiB, sha256 checked |
| Experts | Q6_K-class GGUF quants | ~6.4-bit GPTQ trellis codes, 38 outlier experts BF16 |
| Per-layer token table | `per_layer_token_embd` on the CPU | E4M3 n-gram table, 19.07 GiB, pinned host RAM |
| Drafter | Qwen's MTP head, 2 drafts | Qwen's MTP head: 2 drafts fixed, or up to 6 with adaptive depth (the model card's flags) |
| KV cache | f16 | bf16 |

128K does not fit on the R9700 alone for llama.cpp once the MTP context is allocated (the router's preset spreads
over both cards), so both ran at 80K.

## Results

| test (tok/s) | llama.cpp, UD-Q6_K_XL, MTP 2 | Radiance, IQ6R, MTP 2 | Radiance, IQ6R, MTP up to 6 adaptive |
|---|---|---|---|
| decode, short prompt | 133.3 | 217.4 | 220.9 |
| decode at ~2K | 127.1 | 205.9 | 198.9 |
| decode at ~8K | 127.9 | 208.5 | 211.7 |
| decode at ~30K | 120.2 | 213.7 | 194.7 |
| decode at ~60K | 116.6 | 188.3 | 229.0 |
| prefill ~2K | 3005 | 10031 | 9781 |
| prefill ~8K | 3218 | 8617 | 8513 |
| prefill ~30K | 2919 | 8280 | 8227 |
| prefill ~60K | 2928 | 8138 | 8090 |
| 1 / 2 / 4 streams, aggregate | 133 / 170 / 180 | 218 / 333 / 402 | 234 / 344 / 383 |

Short-prompt decode is 8 replies of up to 512 tokens (4 prompts, twice). Each depth row is one reply of 150-256
tokens after a wikitext prompt of that length, so those are noisy (about ±10%). Raw JSON, server logs and the
Radiance configs: [run-20261210-1637/](benchmarks/radiance-q6/run-20261210-1637/).

- **Prefill is the big change.** On 2026-12-07 Radiance 2.6 at IQ4 prefilled at about the same speed as llama.cpp
  (~3,300 tok/s). Radiance 2.8 at IQ6R is 2.7-3.3x faster at every length.
- **Decode** is 1.6-1.8x llama.cpp's, up from 1.5x in the IQ4 test (233 vs 151 tok/s then). Up to 6 drafts with
  adaptive depth is 6-9% faster on three of the four prompts (code, proof, explanation) and 3% slower on the story,
  which also ran longer; token-weighted, the two arms come out level.
- **Several users at once** is where the gap is widest: 402 against 180 tok/s with 4 streams.

## Limits on this PC

Host RAM decides what runs. Radiance pins the 19.07 GiB n-gram table and keeps 4 GiB spare, so its first start
failed by 0.2 GiB on the 30 GB PC until its host prefix cache was set to 0 (`prefix-cache-mib: 0`). Free RAM was
about 5 GB while it served. The same IQ6R with a BF16 n-gram table (38 GiB) cannot run here at all, and a prefix
cache for agent sessions has no room.

An 8-bit build (IQ8R, 54 GiB) puts about 35 GiB on the GPU, more than the R9700's 32 GB; it would need tensor
parallel across the R9700 and the 16 GB RX 9070 XT, which was not tried.

## Quality

Not measured here. The model card scores the file against BF16 on its own corpus (Radiance 2.6, 223 documents):
mean KL 0.1593, median 0.0041, top-1 91.0%, against 0.1518 for Unsloth's UD-Q8_K_XL scored the same way. The
llama.cpp KLD for UD-Q6_K_XL in [qwen4-35B-A3B.md](qwen4-35B-A3B.md) (0.0276) uses a different corpus and method, so
the two cannot be compared. Radiance's replies in the run (saved in the JSON) read normally.

## Trade-offs

No GGUF: every model needs a `.rad` build, and neither the fork's work nor the GGUF library carries over. It is a
one-person project, runs as a separate engine beside the router, and on this PC uses most of the RAM.
