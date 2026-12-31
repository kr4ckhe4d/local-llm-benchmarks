# Radiance vs llama.cpp: Qwen4-35B-A3B at ~6 bits on one R9700

Radiance ([codeberg StillDeadcode/radiance](https://codeberg.org/StillDeadcode/radiance)) is an inference engine built
only for RDNA4 cards. It does not read GGUF: models come as its own `.rad` containers, quantised with its own
formats. On 2026-12-10 it served Qwen4-35B-A3B at ~6 bits on the R9700 alone at **1.65x the llama.cpp fork's decode
speed, about 3x its prefill, and 2.2x its 4-stream throughput**, against the [UD-Q6_K_XL](qwen4-35B-A3B.md) GGUF
the router serves. Evidence: [benchmarks/radiance-q6/](benchmarks/radiance-q6/). Against BF16 its output is as close as the
GGUF's (KLD 0.028 vs 0.027, same top token 95.8% vs 96.4%; [Quality](#quality)).

**A quicker setup (2026-12-24):** [below](#quicker-starts-and-follow-ups-and-5-faster-writing-2026-12-24). The same model file at the same accuracy, but a follow-up turn starts in
0.16 s instead of 0.45, coding turns are written about 5% faster, and the model loads in 8 s instead of 61. On the router since 2026-12-24.

**512K window (2026-12-31):** the three Qwen4 presets, `-512k` instead of `-256k`, with an 8-bit KV cache: [radiance-256k.md](radiance-256k.md#qwen4-back-to-512k-2026-12-31).

## Quicker starts and follow-ups, and 5% faster writing (2026-12-24)

The user asked whether Qwen4 could be made faster as well, after [Mistral 5 Nano](mistral5-nano-radiance.md#faster-234-toks-on-coding-turns-up-from-121-2026-12-23) (1.9 times) and
[Muse Glimmer](glimmer-uncensored-radiance.md#faster-and-more-accurate-on-two-cards-2026-12-24) (1.8 times). There was much less to find here: this setup had been tuned when it was
made (up to 6 drafts a step with an adaptive stop, lighter number formats). Writing gains about 5%. The waits shrink a lot more: the first token of a follow-up turn, a new conversation, the model's load, and
most of all several sessions at once.

**On the router since the evening of 2026-12-24** as `qwen4-35B-A3B-radiance-iq6r-256k`, under the same names as before
([radiance/qwen4-35B-A3B-iq6r.yaml](radiance/qwen4-35B-A3B-iq6r.yaml)). The setup of 2026-12-12 is kept in [preset-20261224.yaml](benchmarks/qwen4-speed/preset-20261224.yaml).

| | setup of 2026-12-12 | **new setup** |
|---|---:|---:|
| First token of a follow-up turn, average (median) | 0.45 s (0.34) | **0.16 s** (0.13) |
| A whole follow-up reply (about 240 tokens) | 1.09 s | **0.75 s** |
| Follow-ups that waited over a second | 21 of 264 (up to 3.0 s) | 2 of 264 (up to 2.4 s) |
| First token of a new conversation (~19K tokens) | 2.00 s | **1.38 s** |
| ... of a long one (~65K tokens) | 6.26 s | **5.06 s** |
| Writing, coding turns | 385 tok/s | **404 tok/s** (+5.2%, 95% interval 1.9 to 9.0) |
| Tokens a step (accepted drafts included) | 3.38 | 3.79 |
| One step | 8.8 ms | 9.4 ms |
| Writing, over 24 whole coding runs (about 800 replies) | 385 tok/s | **409 tok/s** |
| ... a reply there, with the wait before it | 1.58 s | **1.19 s** |
| agent-eval's 8 hardest tasks x3, thinking on | 24/24, 1.3 min a run | **24/24**, 1.0 min a run |
| Three coding sessions at once: tokens a second, waits included | 151 | **378** |
| ... first token of a follow-up turn | 1.48 s | **0.14 s** |
| Standard test, greedy, short prompts | 364 tok/s | 366 tok/s |
| ... at 30K / 112K / 183K tokens | 358 / 332 / 267 | 341 / 288 / 317 |
| Reading a 30K / 109K / 184K-token prompt | 11.3K / 11.1K / 10.7K tok/s | 13.4K / 11.8K / 9.8K tok/s |
| Four requests at once, total | 631 tok/s | 601 tok/s |
| KLD against BF16 (lower is closer) | 0.0283 | 0.0284 |
| Same top token as BF16 | 95.95% | 95.95% |
| Loading | 61 s | **8 s** |
| Locked RAM | 28.4 GiB | 36.1 GiB |

How it was measured: the waits, the writing and the steps come from [replay-bench.py](benchmarks/mistral5-nano/radiance/replay-bench.py), which sends saved agent-eval conversations
again: Mistral 5 Nano's on the 8 hardest tasks (twice, with replies of up to 400 and up to 800 tokens), Qwen4's own, and Cascade 3's long ones (26K to 103K tokens); thinking at
effort `high`, the preset's own sampling, 360 replies a setup ([pool.py](benchmarks/qwen4-speed/pool.py) puts them together and resamples the conversations for the interval). The
standard test is [engine-bench.py](benchmarks/radiance-q6/engine-bench.py), one run each, so differences of 5 to 10% in it are mostly noise. Several sessions at once:
[parallel.py](benchmarks/qwen4-speed/parallel.py). Everything on both cards with the 256K window, on one day, in [benchmarks/qwen4-speed/](benchmarks/qwen4-speed/).

One thing got slower: with two to four requests at once, each writes 3 to 9% slower than before (both tests agree; it comes with 2.13.0, not with the longer chains). In
real sessions the shorter waits outweigh that by far: two at once get 295 tokens a second in all instead of 174, three get 378 instead of 151.

### Where it comes from

One set of coding turns (six a conversation, up to 800 tokens each, 144 replies a row), one change after the other:

| Change | Writing, tok/s | step with 2 / 4 / 6 drafts, ms | tokens a step | follow-up's first token | new conversation |
|---|---:|---:|---:|---:|---:|
| the setup of 2026-12-12: Radiance 2.9.0, up to 6 drafts a step | 365 | 7.51 / 9.37 / 11.33 | 3.20 | 0.37 s | 2.00 s |
| Radiance 2.13.0, `draft-hybrid: off` | 361 | 7.85 / 9.51 / 11.44 | 3.24 | 0.18 s | 1.37 s |
| + a matrix kernel that is launched ahead | 383 | 7.57 / 9.25 / 11.12 | 3.36 | 0.18 s | 1.37 s |
| + up to 7 drafts, `prefix-resume: nearest` | 380 | 7.57 / 9.19 / 10.86 | 3.35 | 0.14 s | 1.38 s |
| **+ up to 15 drafts** | **392** | 7.57 / 9.20 / 10.87 | 3.65 | 0.14 s | 1.38 s |

The text of two setups differs, so a row's tok/s is good to about 4%. The step times do not depend on the text and repeat to within 1%.

- **Radiance 2.13.0** brings the waits down, not the writing. It keeps the snapshots of the recurrent layers, which a follow-up turn resumes from, in RAM. 2.9.0 wrote them to
  the SATA drive and lost some while the drive was busy ("checkpoint not committed" in its log), and the follow-up then read thousands of tokens again: worst with several
  sessions at once. Its steps are 3% slower, the price of a barrier that fixes a freeze of two-card setups (Radiance
  [issue 1008](https://codeberg.org/StillDeadcode/radiance/issues/1008): both cards at 100% and no more tokens, reported with Qwen4 up to 2.10.1). The setup of 2026-12-12 still
  has that flaw, though no freeze has been noticed here.
- **The matrix kernel** wins that 3% back. Radiance queues most of a step's work ahead: a "chained" kernel is launched early and waits on the card for the one before it. In
  2.11.0 the recurrent layers got a new int8 matrix kernel that cannot do this, 30 times a step. One compare changed in the kernel library
  ([patch-libr4d.py](benchmarks/qwen4-speed/patch-libr4d.py)) makes it take the older kernel, which can. The answers stay the same (KLD 0.0284 with either).
- **`prefix-resume: nearest`** lets a follow-up resume at the last snapshot instead of the last full 2,048 tokens, so about 900 tokens fewer are read again.
- **Longer chains of drafts.** The drafter goes on for as long as it is sure (it has to be 85% sure), so a higher limit only matters where the text is easy to guess. Until now a limit
  above 7 made *every* step 0.4 ms slower, because the model's plugin then dropped the kernel that does two of the recurrent layers' jobs in one. The kernel itself has served short
  steps behind a deeper cache since Radiance 2.5.0; only the plugin's rule was never updated. [deep-chain.patch](benchmarks/qwen4-speed/deep-chain.patch) changes that one
  condition: steps of up to 7 drafts stay as fast as they were, and only the longer ones take the two slower kernels. The limit can go to 15 for no extra VRAM.
- **Loading** is quick because the model file now lies on the NVMe drive instead of the SATA one. The old setup loads as fast from there.

[build-image.sh](benchmarks/qwen4-speed/build-image.sh) makes the image (`radiance:qwen4-deep-chains`) from the 2.13.0 release with these two changes, in about three minutes.

### Checks

All on the preset exactly as the router starts it ([run-served/](benchmarks/qwen4-speed/run-served/)), on both cards:

- **Accuracy:** KLD against BF16 0.0284, the same as the setup of 2026-12-12 position by position (+0.0001 ± 0.0003).
- **Accuracy while drafting:** the probabilities written with drafts were compared with those the server gives when it reads the same text back
  ([write-check.py](benchmarks/qwen4-speed/write-check.py)). They differ by 0.024 with chains of up to 15, 0.020 on the release with up to 7 and 0.022 in the old setup: the model's own
  rounding noise. On the same text the longer chains make no difference (-0.0008 ± 0.0015).
- **Coding:** 24 of 24 on agent-eval's 8 hardest tasks x3 with thinking on, as before, with as many turns (33.5 a run, 32.7 before) and no false claims. The runs were shorter, 1.0 min
  against 1.3, but with this much spread between runs that is not proven (p = 0.35, task by task). The model's own part is clearer: 1.19 s a reply instead of 1.58
  ([agent-eval.md](agent-eval.md#thinking-on-the-8-hardest-tasks-2026-12-23-to-30-qwen4-mistral-5-nano-and-both-glimmers-solve-all-24-runs)).
- **Image and tools:** read the probe image right and made two tool calls at once, then answered from both.
- **Through the router** ([router-20261224/](benchmarks/qwen4-speed/router-20261224/), [router-check.sh](benchmarks/qwen4-speed/router-check.sh)): the speed is the same. Coding turns
  406 tok/s with 0.14 s to a follow-up's first token, where the same three sets without the router gave 382 and 0.14 (the replies are sampled, so the text differs); the standard test
  365. The router's own short probe, one greedy coding prompt, went from 459 (2026-12-19) to 529 tok/s. Image, two tool calls, the thinking levels and 5 of 5 facts at 241K
  tokens are right there too. The first request after an unload is answered in 8 s. With the idle limit set to 20 s for the test, a reply of 25 s was not cut off, and afterwards
  both cards and the RAM were free. An unload takes 1 s, where Radiance 2.8 hung on exit and had to be killed (5.5 s).
- **Recall:** 5 of 5 facts at 120K and at 240K tokens. A 240K-token prompt is read in 24.8 s, and it writes 285 tok/s at that depth.
- **Thinking levels:** none, low, medium and high all act, with the right answer each time.
- **Freezes:** none in 40 minutes of mixed traffic, one to four sessions at once ([soak.py](benchmarks/qwen4-speed/soak.py): 2,232 requests, 453K tokens written, 78 replies cut off by
  the client, no errors). The longest silence inside a reply was 0.29 s. The freezes in the Radiance issue came after 20 to 60 minutes, so this is good evidence, not proof.

### Tried and not used

- **5-bit experts.** StillDeadcode's newer [IQR-V4 series](https://huggingface.co/StillDeadcode/qwen4-35b-a3b-iqr-v4) packs the experts at 5 bits with a better calibration. Put into our
  file ([take-weights.py](benchmarks/qwen4-speed/take-weights.py) fetches only those weights, 23 of the 47.5 GB), they make a step 3% faster and read prompts 8% faster, but the
  answers move away from BF16: KLD 0.0328 against 0.0284 (+0.0044 ± 0.0016, [kld-paired.py](benchmarks/qwen4-speed/kld-paired.py)).
- **DFlash2 drafters** in place of the model's own: 241 tok/s (RadixArk's) and 270 (one tuned for agents) against 337 with the model's own in the same setup. They guess seven
  tokens in one pass, but only about a quarter of those are accepted, and a step takes longer.
- **Another way of stopping**: with the stop decided before each draft instead of one draft late, steps are 2% slower and nothing is gained. Letting the drafter go on when it is
  less sure (60 or 70% instead of 85) gains nothing either: it drafts more and gets less accepted.
- **Copying drafts from earlier text** (`draft-hybrid`, on by default in 2.13.0): 3% slower steps, no more tokens.
- **A second kernel edit**, for the attention layers: steps another 1.6% faster, but reading 3 to 4% slower.
- **The cards' exchanges packed to 8 bits** (`tp-wire: wht6`): a 68K-token conversation is read 8% faster (4.86 s against 5.27), writing is the same, and it rounds. Left out.
- 8-bit KV cache, the n-gram table in RAM, the word embeddings in VRAM, room for every expert in VRAM, wider reading steps: nothing gained, or less room for conversations.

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
the IQ6R's speed of then and its quality ([8-bit](#8-bit-iq8r-runs-on-both-cards-no-better-than-the-iq6r-here); [faster since 2026-12-31](#8-bit-faster-344-toks-on-coding-turns-up-from-229-2026-12-31)).

## In the router

Since 2026-12-10 the router serves it as `qwen4-35B-A3B-radiance-iq6r-128k` (now `-256k`, and since 2026-12-24 with the
[quicker setup](#quicker-starts-and-follow-ups-and-5-faster-writing-2026-12-24)). Since 2026-12-11 it is the only Qwen4 preset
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
Since 2026-12-11 the IQ8R is also in the router as its own preset, `qwen4-35B-A3B-radiance-iq8r-128k` (now `-256k`, and since 2026-12-31 with a [quicker setup](#8-bit-faster-344-toks-on-coding-turns-up-from-229-2026-12-31))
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

### 8-bit, faster: 344 tok/s on coding turns, up from 229 (2026-12-31)

The user asked whether the IQ8R could move to the quicker Radiance as well. It could: the same 8-bit weights now draft with Qwen4's own MTP block on Radiance 2.13.0, as the default Qwen4 does. It writes
half as fast again and answers just as accurately. The 6-bit IQ6R is still faster (392 tok/s on the same coding turns, a follow-up starts in 0.14 s) and as accurate, so it stays the default.

**On the router since 2026-12-31** as `qwen4-35B-A3B-radiance-iq8r-256k`, under the same names as before ([radiance/qwen4-35B-A3B-iq8r.yaml](radiance/qwen4-35B-A3B-iq8r.yaml)). The settings before it are kept
([preset-20261231.yaml](benchmarks/qwen4-iq8r-speed/preset-20261231.yaml)); their model file was deleted the same day. Going back means downloading it again from [StillDeadcode/qwen4-35b-a3b-iq8r-rtn](https://huggingface.co/StillDeadcode/qwen4-35b-a3b-iq8r-rtn).

| | setup of 2026-12-11 | **new setup** |
|---|---:|---:|
| Writing, coding turns | 229 tok/s | **344 tok/s** |
| ... with Qwen4's own and the long sessions added | 237 tok/s | **353 tok/s** (+49%, 95% interval 43 to 56) |
| Tokens a step (accepted drafts included) | 2.03 | 3.60 |
| One step | 8.6 ms | 10.2 ms |
| First token of a follow-up turn, average (median) | 0.85 s (0.62) | **0.29 s** (0.27) |
| A whole follow-up reply | 1.93 s | **0.98 s** |
| Follow-ups that waited over a second | 34 of 152 | **0 of 152** |
| First token of a new conversation (~19K tokens) | 2.78 s | **2.18 s** |
| ... of a long one (~68K tokens) | 11.1 s | **8.6 s** |
| KLD against BF16 (lower is closer) | 0.0265 | 0.0263 |
| Same top token as BF16 | 96.3% | 96.3% |
| Standard test, greedy, short prompts | 293 tok/s | **340 tok/s** |
| ... at 30K / 110K tokens | 257 / 209 | 290 / 207 |
| Reading a 30K / 110K-token prompt | 8.3K / 7.9K tok/s | 8.7K / 6.8K tok/s |
| Four requests at once, total | 518 tok/s | 518 tok/s |
| Loading | 73 s | **10 s** |
| Locked RAM | 34.9 GiB | 42.6 GiB |

How it was measured: as for the [quicker IQ6R](#quicker-starts-and-follow-ups-and-5-faster-writing-2026-12-24), 192 replies a setup (the first row is 144 of them, the set of the IQ6R's change-by-change table; the steps and follow-ups are over all 192), both on the same day, both cards, 256K window, without the router; the standard test is one run
each, so differences of 5 to 10% in it are mostly noise ([run.sh](benchmarks/qwen4-iq8r-speed/run.sh), [run.log](benchmarks/qwen4-iq8r-speed/run.log)). What it does not gain: the greedy test shows no difference in writing at 110K
tokens, nor with four requests at once, and one ~110K-token prompt was read 14% slower.

- **The file:** [build.sh](benchmarks/qwen4-iq8r-speed/build.sh) leaves the DFlash2 drafter out of StillDeadcode's IQ8R and puts in the MTP block of the router's 6-bit file. Every other weight is copied as it was stored and read back to
  compare. 58.6 GB, on the NVMe, made in four minutes.
- **The engine:** the default Qwen4's image and drafting settings (up to 15 drafts a step, for as long as the drafter is sure). The uncensored Qwen4's 8-bit build showed on 2026-12-24 that the drafter brings most of the speed and the engine
  most of the shorter waits ([huihui-qwen4-inkling.md](huihui-qwen4-inkling.md#where-it-comes-from)). Radiance 2.10.1 had served the IQ8R as garbage; 2.13.0 does not.

**Checks**, on the preset as the router starts it:

- **Accuracy:** new minus old, position by position, KLD -0.0002 ± 0.0003. The probabilities written with drafts differ from those of reading the same text by 0.021 (the IQ6R: 0.024), the model's own rounding noise.
- **Recall:** 5 of 5 facts at 241K tokens; it then writes 210 to 220 tok/s (the setup before: 185 at 246K on 2026-12-19).
- **Image, two tool calls at once, thinking levels:** right, the same as the default Qwen4.
- **Freezes:** none in 12 minutes of mixed traffic, one to four sessions at once (434 requests, 82,705 tokens written, no errors; longest silence within a reply 0.76 s).
- **Through the router** ([router-20261231/](benchmarks/qwen4-iq8r-speed/router-20261231/)): asked for by an old name it loads and answers in 10 s; 342 tok/s on coding turns with 0.29 s to a follow-up's first token; the short probe went
  from 405 (2026-12-19) to 439 tok/s. Changing between it and the IQ6R takes 12 to 13 s, loading included.
- **Not run:** the agent-eval coding tasks.

## Trade-offs

No GGUF: every model needs a `.rad` build, and neither the fork's work nor the GGUF library carries over. It is a
one-person project and runs as a separate engine (the router reaches it through a shim). On this PC the
n-gram table must be read from disk to leave RAM free; from the NVMe that costs nothing measurable, but it takes
19 GiB of that drive.
