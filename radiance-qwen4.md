# Radiance vs llama.cpp: Qwen4-35B-A3B at ~6 bits on one R9700

Radiance ([codeberg StillDeadcode/radiance](https://codeberg.org/StillDeadcode/radiance)) is an inference engine built
only for RDNA4 cards. It does not read GGUF: models come as its own `.rad` containers, quantised with its own
formats. On 2026-12-10 it served Qwen4-35B-A3B at ~6 bits on the R9700 alone at **1.65x the llama.cpp fork's decode
speed, about 3x its prefill, and 2.2x its 4-stream throughput**, against the [UD-Q6_K_XL](qwen4-35B-A3B.md) GGUF
the router serves. Evidence: [benchmarks/radiance-q6/](benchmarks/radiance-q6/). Against BF16 its output is as close as the
GGUF's (KLD 0.028 vs 0.027, same top token 95.8% vs 96.4%; [Quality](#quality)).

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

Host RAM decides what runs with the table pinned (the router config reads it from disk instead, below). Radiance pins the 19.07 GiB n-gram table and keeps 4 GiB spare, so its first start
failed by 0.2 GiB on the 30 GB PC until its host prefix cache was set to 0 (`prefix-cache-mib: 0`). Free RAM was
about 5 GB while it served. The same IQ6R with a BF16 n-gram table (38 GiB) cannot run here at all, and a prefix
cache for agent sessions has no room.

An 8-bit build (IQ8R, 54 GiB) puts about 35 GiB on the GPU, more than the R9700's 32 GB. Across both cards it runs, at
the IQ6R's speed and quality ([8-bit](#8-bit-iq8r-runs-on-both-cards-no-better-than-the-iq6r-here)).

## In the router

Since 2026-12-10 the router serves it as `qwen4-35B-A3B-radiance-iq6r-128k`. Since 2026-12-11 it is the only Qwen4 preset
and the launchers' default: the llama.cpp UD-Q6_K_XL and Q8_0 files and their presets were deleted (the IQ6R, IQ8R and
GGUFs all scored the same against BF16, [8-bit](#8-bit-iq8r-runs-on-both-cards-no-better-than-the-iq6r-here)). It
answers to the old preset names (`qwen4-35B-A3B-q6-vision-128k`, `-256k`, `qwen4-128k`, ...) through the preset's
`alias` and the yaml's `aliases:`, both needed because the router forwards the name as sent. With no thinking setting
in a request it thinks briefly; `reasoning_effort: none` or `enable_thinking: false` turns it off. A default of
`reasoning_effort: off` in the yaml cannot be set: Radiance checks it against `enable_thinking=true` at startup and
refuses.

**Thinking caps (2026-12-11).** On a large task the model could think through a client's whole reply budget and
write nothing: in DeepSeek Harness, at its default 16384-token reply limit, three replies in a row were 16384 tokens
of thinking, even on "Low" (to Qwen4, `low` is only a hint). Both Qwen4 yamls now set `reasoning-effort-budgets`;
Radiance ends the thinking at the cap and the model answers. Qwen4's template takes only `low`, `high` and `xhigh`
(a budget for `medium` stops startup), so `medium` maps to `high`:

| effort | thinking cap | DSH level | test: single-file scientific calculator, 32K reply limit |
|---|---:|---|---|
| `low` | 2,048 | Low | 2,049 thinking + 13.4K answer, complete (102 s) |
| `high` (and `medium`; no effort = `high`) | 8,192 | Medium | 8,193 + 7.8K, complete (50 s) |
| `xhigh` | 12,288 | High | 12,289 + 17.2K, complete (130 s); a 16K cap ran out of room at 32K |

The DSH templates give the Radiance models `maxTokens: 32768` and map Low / Medium / High to `low` / `high` /
`xhigh`.

A LOCAL option on the fork's `router`
branch, `router-exec` ([patch](patches/llama-router-exec.patch)), makes the router start
[radiance/radiance-child.py](radiance/radiance-child.py) for that preset instead of llama-server. The shim runs the
container from [radiance/qwen4-35B-A3B-iq6r.yaml](radiance/qwen4-35B-A3B-iq6r.yaml) and speaks the router's child
protocol. On unload, a switch to another model, the idle timeout, a router stop or the shim being killed, the
container is removed and the shim exits only once the cards' VRAM and the RAM are back, so the next model never
starts beside it. Each path was tested; the memory came back within 0.3-2.1 s on one card. Since the evening of
2026-12-10 the preset runs on both cards (see "Both cards" below): the shim takes the cards from `tp` and waits for
each to be free. Load, a reply, switches to and from the llama.cpp Q6 preset, unload and a SIGKILL of the shim were
tested again: no overlap, and both cards back to idle (57 / 816 MiB) every time. With two cards Radiance 2.8 does
not exit on SIGTERM (both ranks print their final stats, then it hangs), so the shim gives it 5 s before Docker
kills it: an unload takes 5.5 s, the RAM comes back at once.

The served config differs from the benchmark: both cards (since the evening, below), 128K context (bf16 KV fits only with the vision encoder in host RAM),
up to 6 MTP drafts, and the n-gram table read from the `.rad` file on demand (`ngram-placement: disk`) instead of a
19 GiB pinned copy, so it cannot run the PC out of RAM:

On the R9700 alone, before the switch to both cards:

| | table pinned in RAM | table read from disk |
|---|---|---|
| RAM available while loaded | ~4.4 GiB | 23.2 GiB |
| locked RAM | ~21 GiB | 2.0 GiB |
| load time | ~110 s | 58 s |
| decode, short prompt | 220.9 tok/s | 190.1 tok/s |
| prefill ~8K / ~30K | 8,513 / 8,227 tok/s | 1,647 / 876 tok/s |

Radiance reads missed rows with direct reads that bypass the page cache, one per prompt token, and the file sits on a
SATA SSD (`/`), so long prompts pay for it: a 30K prompt takes 34 s instead of 3.7 s. Copying the table to the NVMe
(`disk=DIR`, a one-time 19 GiB write) recovers all of it and is what the router uses now (see "The table on the
NVMe" below); it leaves the NVMe ~5 GB free. Measured through the router: [router-disk-ngram-20261210/](benchmarks/radiance-q6/router-disk-ngram-20261210/).

## Both cards

Tensor parallel over the R9700 and the RX 9070 XT (`tp: 2`, ROCm devices 0 and 1), otherwise the router's config
(128K, table read from disk), measured 2026-12-10 with [tp2.sh](benchmarks/radiance-tp2/tp2.sh):

| | R9700 alone | both cards, 128K, 6.5 GiB host pool | both cards, 64K, 5 GiB host pool |
|---|---|---|---|
| decode, short prompt | 190.0 | 252.6 | 232.1 |
| decode at ~8K / ~30K | 163.5 / 149.3 | 234.9 / 231.6 | 245.8 / 246.2 |
| prefill ~8K / ~30K | 2,029 / 835 | 1,842 / 1,991 | 343 (first prompt, cold) / 1,925 |
| 1 / 2 / 4 streams, total | 210 / 311 / 332 | 281 / 400 / 445 | 265 / 428 / 438 |
| locked RAM | 2.0 GiB | 9.4 GiB | 7.8 GiB |
| RAM available while loaded | 23.4 GiB | 15.6 GiB | 17.2 GiB |

Near the full context (2026-12-10, [run-20261210-1825-long/](benchmarks/radiance-tp2/run-20261210-1825-long/)):

| | R9700 alone | both cards, 128K, 6.5 GiB host pool |
|---|---|---|
| prefill ~60K | 2,111 tok/s (29 s) | 1,277 tok/s (46 s, first prompt after load) |
| prefill ~118K | 1,602 tok/s (74 s) | 1,634 tok/s (72 s) |
| decode at ~60K | 181.2 | 224.5 |
| decode at ~118K | 205.0 | 253.8 |

Decode does not fall with depth: 30 of the 40 layers are linear attention with a fixed-size state, and the other 10 (plus the MTP head)
read a bf16 KV cache that stays on the card. The single reply per point moves with how well MTP drafts that stretch
of text, which is why ~118K reads faster than ~30K. Reading the prompt is where long context costs: about 75 s for
118K tokens on either setup, mostly the n-gram table's rows coming off the SATA SSD (15 s from the NVMe, below).

Both cards decode about a third faster and hold up better at depth; at 30K the two ranks share the table's disk
reads, so prefill there doubles. Three things limit it:

- **No uneven split for Qwen4.** `expert-split` only applies to architectures that hand each card whole experts
  (GLM5-Next, ERNIE 5.5, DeepSeek 4.1). Qwen4 slices every expert in half, so the 16 GB card must hold as much as
  the R9700: the plain `tp: 2` start was refused (experts 9.83 GiB against the 11.79 GiB needed on the 9070 XT),
  and `expert-split: 64,192` / `96,160` changed nothing. Loaded, the R9700 uses 14.8 of its 32 GB.
- **RAM is the price.** The overflow goes to a pinned host pool (`host-pool-mib`, split evenly between the ranks);
  6.5 GiB is about the smallest that loads at 128K. That is 7.4 GiB more locked RAM than the one-card config, still
  far from running out. This is what the router serves now (`tp: 2`, `host-pool-mib: 6656`).
- **The n-gram table does not move to VRAM as Radiance 2.8 stands.** A device kernel for the lookup exists (it is
  what reads the pinned copy in `ram` placement), but `vram` placement wants the whole 19 GiB on every card, and the
  9070 XT has no room. The R9700 has ~17 GiB idle under `tp: 2`, so the fork's
  [ngram-split branch](https://github.com/kr4ckhe4d/radiance/blob/ngram-split/docs/NGRAM-SPLIT.md) adds
  `--ngram-vram-mib`: one range, its first part in the R9700's VRAM and the rest in pinned RAM. It builds and passes
  the host tests but cannot load here: the 9070 XT must map the whole table, and the peer VRAM and host memory it
  maps share its 15.2 GiB GTT limit (12 GiB of VRAM plus 4 GiB of RAM is refused, 10 plus 4 is not). The 9070 XT
  also reads the R9700's VRAM at only 23-26 GB/s, no faster than pinned RAM, so the split would not have beaten the
  NVMe copy below. That research
  also found the disk-read slowness is the SATA SSD (24K random reads/s against 392K on the NVMe; fixed below), and
  that the lookups have no small hot set worth caching in VRAM. (An earlier version of this page said the lookup had host
  kernels only; that was Radiance's fixed error text, not the code.)

### The table on the NVMe

The table rows were the bottleneck. `ngram-placement: disk=DIR` makes Radiance copy only the table (19.07 GiB) to
`DIR/ngram-<id>.bin` once (41 s on first start) and read rows from that file instead of the `.rad` on the SATA SSD.
Same reads, same 80 MiB row cache, same RAM; the 990 PRO answers random 512 B reads ~16x faster (392K/s against
24K/s at queue depth 32). Measured 2026-12-10, router config otherwise unchanged
([run-20261210-1903-nvme/](benchmarks/radiance-tp2/run-20261210-1903-nvme/)):

| | R9700 alone, SATA | R9700 alone, NVMe | both cards, SATA | both cards, NVMe |
|---|---|---|---|---|
| decode, short prompt | 190.0 | 213.2 | 252.6 | **315.7** |
| decode at ~8K / ~30K | 163.5 / 149.3 | 218.7 / 198.7 | 234.9 / 231.6 | 276.4 / 300.7 |
| prefill ~8K / ~30K | 2,029 / 835 | 8,341 / 8,192 | 1,842 / 1,991 | 8,251 / 9,452 |
| prefill ~60K | 2,111 (29 s) | 8,126 (7.3 s) | 1,277 (46 s) | 8,287 (7.2 s) |
| prefill ~118K | 1,602 (74 s) | 7,919 (15.0 s) | 1,634 (72 s) | 7,314 (15.7 s) |
| decode at ~60K / ~118K | 181.2 / 205.0 | 191.8 / 216.3 | 224.5 / 253.8 | 308.4 / 292.6 |
| 1 / 2 / 4 streams, total | 210 / 311 / 332 | 226 / 348 / 371 | 281 / 400 / 445 | 311 / 546 / 620 |
| locked RAM | 2.0 GiB | 2.0 GiB | 9.4 GiB | 9.4 GiB |

Prompts read 4-5x faster and decode gains a quarter on both cards: each decoded token (and each MTP draft) looks up
16 table rows, so the SATA SSD was holding back decode too. The router serves the NVMe copy since 2026-12-10
(load 63 s, unload frees both cards and the RAM). Wear is reads only; the copy is written once. Deleting it costs a
41 s refill on the next start.

## Quality

**Against BF16 the two are about equal.** Measured 2026-12-10 with [chat-kld.py](benchmarks/chat-kld.py): the BF16
GGUF (113 GB, too big for this PC, run on a rented H200 for $0.82 of Modal's free credit,
[qwen4-bf16-kld/modal_kld.py](benchmarks/qwen4-bf16-kld/modal_kld.py) `chatref`) answers 32 chat prompts (code,
knowledge, reasoning, writing; thinking off) greedily; each file is then teacher-forced along those answers at home
and its top-20 log-probabilities compared with BF16's at every position (4,520 positions). Top-20 because Radiance
serves at most 20 alternatives; the llama.cpp files were scored the same way. Radiance ran the router's config
([qwen4-q6-quality/](benchmarks/qwen4-q6-quality/), `bf16.sh`):

| vs BF16 | mean KLD (top-20) | median | 99% | same top-1 token |
|---|---|---|---|---|
| llama.cpp Q8_0 | 0.0238 ± 0.0014 | 0.00014 | 0.43 | 96.5% |
| llama.cpp UD-Q6_K_XL (served before) | 0.0267 ± 0.0016 | 0.00014 | 0.45 | 96.4% |
| **Radiance IQ6R** | 0.0280 ± 0.0016 | 0.00014 | 0.49 | 95.8% |
| llama.cpp UD-IQ4_XS (for scale) | 0.0509 ± 0.0030 | 0.00030 | 0.81 | 95.2% |

Paired over the same positions, Radiance minus llama.cpp's Q6: KLD +0.0013 ± 0.0016 (no measurable difference) and
the same top token 0.6 ± 0.3 points less often (borderline). By prompt group the KLD is a wash (code 0.0081 vs
0.0090, knowledge 0.044 vs 0.042, reasoning 0.012 vs 0.010, writing 0.060 vs 0.057). Both ~6-bit files sit close to
Q8_0 and about half way to the 4-bit file's drift.

**A Q8_0 reference had suggested a bigger gap.** Scored first against the Q8_0 GGUF on llama.cpp (Q8_0's own
answers, [run.sh](benchmarks/qwen4-q6-quality/run.sh)), llama.cpp's Q6 read 0.0190 and Radiance 0.0276 (same top
token 97.1% vs 96.3%). The BF16 run shows why: the Q8_0 itself is 0.024 from BF16, and its errors line up with the
Q6 GGUF's (same quantiser family, same kernels), so it flatters the llama.cpp file. Use BF16 as the reference.

The model card's own figure (Radiance 2.6, 223 documents, against BF16): mean KL 0.1593, top-1 91.0%, against
0.1518 for Unsloth's UD-Q8_K_XL scored the same way, a similar small gap.

## 8-bit (IQ8R): runs on both cards, no better than the IQ6R here

2026-12-11. StillDeadcode's [qwen4-35b-a3b-iq8r-rtn](https://huggingface.co/StillDeadcode/qwen4-35b-a3b-iq8r-rtn) is the
only ~8-bit Qwen4 `.rad`: every linear and expert as rotated int8 (RTN, data-free) with the RadixArk DFlash2 drafter.
It is 54.2 GiB, of which 19.1 GiB is the same n-gram table as the IQ6R's. Its card asks for 2.5.0+ on two R9700s.
Scripts and output are in [benchmarks/radiance-iq8r](benchmarks/radiance-iq8r/).

**It runs on both cards here.** The router's config (128K, bf16 KV, vision in RAM) with DFlash2 up to 7 on an adaptive
window:

- **Host pool:** 11 GiB of pinned host pool, because tp 2 sizes both ranks to the 16 GB card. 8 and 10 GiB are refused
  at startup; each extra GiB of pool frees about half a GiB on each card.
- **RAM:** 13.9 GiB locked, against 9.4 for the IQ6R, which leaves ~10 GiB available.
- **The n-gram table on the NVMe costs no extra space.** Radiance names its table copy from the container's path, size
  and mtime. The IQ8R's table is byte-for-byte the IQ6R's (a full `cmp`, the same bf16 scale 0.008728), so its copy is a
  hard link to the existing one, renamed whenever the `.rad` is replaced (`tabid.py` prints the name).

| both cards, 128K, table on NVMe | IQ8R | IQ6R (router) |
|---|---:|---:|
| decode (tok/s) | 309.1 | 315.7 |
| prefill ~8K / ~30K | 5,492 / 6,053 | 8,251 / 9,452 |
| 1 / 2 / 4 streams, total | 261 / 399 / 534 | 311 / 546 / 620 |
| KLD against BF16 (top-20) | 0.0265 | 0.0280 |
| same top token | 96.3% | 95.8% |
| locked RAM | 13.9 GiB | 9.4 GiB |

**It is not more accurate than the 6-bit builds on this test.** Against the BF16 chat reference ([Quality](#quality)) the
IQ8R's KLD of 0.0265 sits with llama.cpp's Q8_0 (0.0238), UD-Q6_K_XL (0.0267) and the IQ6R (0.0280). The four are
within about two standard errors of one another; the top-20 approximation and the CUDA reference set a floor that 8 bits
does not get under. It is slower to prefill and costs 4.5 GiB more locked RAM, so the IQ6R stays the default (and gets the old Qwen4 names).
Since 2026-12-11 the IQ8R is also in the router as its own preset, `qwen4-35B-A3B-radiance-iq8r-128k`
([radiance/qwen4-35B-A3B-iq8r.yaml](radiance/qwen4-35B-A3B-iq8r.yaml): loads in ~70 s, locks 13.9 GiB, switches with the
IQ6R both ways; its table name stays valid only while the `.rad` is not moved or touched).

**The first download was corrupt, and that looked like an engine bug.** The first copy (2026-12-11 00:06) gave 252 of
4,533 positions a flat distribution (KLD 0.80) and greedy answers like "She is! She is!" (351 of 4,460 tokens "!").
It failed the same on one card, with the drafter off, cold and on Radiance 2.5.0. The cause was in the file:

- Radiance's op oracle (`RADIANCE_OP_ORACLE=*`, every op also run on the CPU) agreed with every GPU kernel, but showed
  the lm_head reading an all-zero row. The residual stream reached 3e33 after layer 18's MoE.
- Layer 18's experts 36 and 37 had scales up to 5e29 where the rest are ~5e-5. A token routed to them blew up, and the
  final norm then zeroed its hidden state. The earlier scan looked only for NaN/inf; `BIG=1 nanscan.py` finds these.
- `sha256sum` did not match Hugging Face's (`34b96ad4...` against `0d1e5635...`). Exactly one 4 MiB block at offset
  9,168 MiB differed; two downloads had been started into the same folder. A fresh download matched.
- On the verified file the failing positions match BF16 and greedy answers hold one "!" in 4,429 tokens (the reference: 2).

## Trade-offs

No GGUF: every model needs a `.rad` build, and neither the fork's work nor the GGUF library carries over. It is a
one-person project and runs as a separate engine (the router reaches it through a shim). On this PC the
n-gram table must be read from disk to leave RAM free; from the NVMe that costs nothing measurable, but it takes
19 GiB of that drive.
