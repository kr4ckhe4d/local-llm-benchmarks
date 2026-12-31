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

**Off the router since 2026-12-31**, at the user's request; the int8 file is on barracuda (`llm-models/radiance/gemma4-12b-i8g/`), its last config is [gem-preset-20261231.yaml](benchmarks/radiance-213/gem-preset-20261231.yaml). From 2026-12-25 until then the router
served the int8 file with Radiance 2.13.0 and coupled drafts, on both cards: 194 tok/s on coding turns instead of 159, and a follow-up starts in 0.22 s instead of 0.39
([below](#faster-194-toks-on-coding-turns-up-from-159-2026-12-25)).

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

## Faster: 194 tok/s on coding turns, up from 159 (2026-12-25)

Radiance 2.13.0 made [Mistral 5 Nano](mistral5-nano-radiance.md), [Muse Glimmer](glimmer-uncensored-radiance.md) and [Qwen4](radiance-qwen4.md#quicker-starts-and-follow-ups-and-5-faster-writing-2026-12-24)
quicker, so the user asked to try it on the models still served by 2.9.0: [Inkling 2 Mini](radiance-inkling.md#faster-205-toks-on-coding-turns-up-from-161-2026-12-25) and this one. The model file stays as
it is. What changes is the engine, how it drafts, and where the file is read from.

**On the router from 2026-12-25 to 31** under the same name ([gem-preset-20261231.yaml](benchmarks/radiance-213/gem-preset-20261231.yaml)). The setup before it is kept as [gem-now.yaml](benchmarks/radiance-213/gem-now.yaml).

| | setup of 2026-12-12 | **new setup** |
|---|---:|---:|
| Writing, coding turns | 159 tok/s | **194 tok/s** (+22%, 95% interval 18 to 26) |
| ... in long sessions (26K to 103K tokens) | 131 tok/s | 153 tok/s |
| Tokens a step (accepted drafts included) | 2.77 | 3.87 |
| One step | 17.4 ms | 19.9 ms |
| First token of a follow-up turn, average | 0.39 s | **0.22 s** |
| First token of a new conversation (~20K tokens) | 2.86 s | 2.73 s |
| ... of a long one (~71K tokens) | 15.6 s | 15.1 s |
| KLD against BF16 (lower is closer) | 0.0058 | 0.0058 |
| Same top token as BF16 | 98.1% | 98.1% |
| Standard test, greedy, short prompts | 196 tok/s | 225 tok/s |
| ... at 30K / 110K tokens | 140 / 108 | 150 / 94 |
| Reading a 30K / 110K-token prompt | 6.5K / 3.9K tok/s | 6.9K / 4.1K |
| Four requests at once, total | 565 tok/s | 527 tok/s |
| Loading | 30 s (SATA SSD) | **5 s** (NVMe) |
| Locked RAM | 30.9 GiB | 30.9 GiB |

VRAM is the same, 14.5 GiB on the R9700 and 15.2 on the RX 9070 XT. With four requests at once the total is 7% lower. The standard test's figures at 30K and 110K
tokens are one greedy reply each, good to about ±10%; the table by length below is steadier.

Measured like [Inkling](radiance-inkling.md#faster-205-toks-on-coding-turns-up-from-161-2026-12-25): 192 saved coding turns sent again, thinking on, the preset's own sampling, both cards, 256K window,
without the router ([benchmarks/radiance-213/](benchmarks/radiance-213/)).

By length of the conversation, on prose instead of code: six sampled replies of up to 500 tokens at each length, all about the same wiki text, thinking off
([very-deep.py](benchmarks/radiance-213/very-deep.py), tabulated by [lengths.py](benchmarks/radiance-213/lengths.py)):

| Tokens before the reply | writing, setup of 2026-12-12 | **new setup** | follow-up's first token, before | **now** |
|---|---:|---:|---:|---:|
| 8K | 166 tok/s | **183 tok/s** | 0.28 s | **0.05 s** |
| 60K | 121 | 126 | 0.40 | **0.20** |
| 120K | 97 | 99 | 0.66 | **0.23** |
| 180K | 77 | 77 | 0.64 | **0.33** |
| 237K | 65 | 67 | 1.19 | **0.77** |

So on prose the writing gain is gone from ~120K tokens on, and what stays is the shorter wait. Six replies a row are good to about ±5 to 12%: only the first row's gain (+11%, 95% interval 0 to 24)
is likely to be more than luck.

### Where it comes from

The same 48 coding turns, one change after the other. The first and the last row are three passes, the others one, which is good to about ±5%:

| Change | Writing, tok/s | tokens a step | one step | follow-up's first token |
|---|---:|---:|---:|---:|
| the setup of 2026-12-12: Radiance 2.9.0, 3 drafts a step | 161 | 2.75 | 17.1 ms | 0.37 s |
| Radiance 2.13.0, same settings | 164 | 2.77 | 16.9 ms | 0.21 s |
| + coupled drafts | 172 | 2.94 | 17.2 ms | 0.21 s |
| + 5 drafts a step instead of 3 | 184 | 3.55 | 19.3 ms | 0.21 s |
| + the drafter's odds softened | 188 | 3.70 | 19.7 ms | 0.21 s |
| **+ up to 10 drafts, as many as pay for themselves, and copied text: the new setup** | **198** | 3.86 | 19.5 ms | 0.22 s |

- **Radiance 2.13.0** itself mostly shortens the wait: a follow-up resumes at the nearest snapshot and re-reads ~1,000 tokens instead of ~1,900.
- **Coupled drafts** ([what that is](radiance-inkling.md#where-it-comes-from)) are taken more often, 79% of the first guesses instead of 74%, so it pays to make more of them. Radiance could not couple this
  model's drafter, Google's small assistant model, which guesses one token after the other. The [patch](benchmarks/radiance-213/coupled-drafts.patch) connects it to the kernel that other models'
  drafters of this kind already use.
- **The assistant is too sure of itself.** Its guesses are right about 78% of the time, but it reports near certainty for most of them. Its odds are therefore softened (temperature 2) before a guess is
  drawn from them.
- **As many guesses as pay for themselves.** Checking a guess takes 1.3 ms in short conversations and 5 ms at 237K tokens. The whole step slows down about as much, so the chance at which a guess is
  worth its time hardly moves: about 0.3 at every length ([steps.py](benchmarks/radiance-213/steps.py), from a log of every step). Radiance can weigh the chance against the time (`draft-depth-load`).
  It is meant for five or more requests at once; here it decides from one request on, with fixed prices that come to 0.3.
- **Why the prices are fixed.** Radiance's default is to learn them while it runs, and this setup's first version did. That works in steady traffic, but it takes ~2,000 steps to notice a change of
  length: after a while of short conversations it wrote 57 tok/s at 237K tokens, less than the 65 of the setup before, and after long ones 146 at 8K tokens instead of 183. A fixed stop on the drafter's own
  confidence was no better: it gained little past ~80K tokens (122 tok/s against 116 on the four longest saved sessions).

Tried and not used: 7 drafts on every step (174 to 180 tok/s), up to 12 (147), the stop without softened odds (152 at 0.2, 169 at 0.35, 186 to 190 from 0.7 up), and 5 drafts without coupling (170).

### Checks

Each against the served file, both cards, as the router would run it ([accuracy.sh](benchmarks/radiance-213/accuracy.sh)):

- **Closeness to the original.** KLD against BF16 is 0.0058, with the same top token at 98.1% of 4,634 positions. Both are the same as before, and so are the single positions (difference 0.0000).
  (Measured with learned prices; how many guesses are made does not touch it.)
- **Drafting leaves the model's odds alone.** Four answers, continued 1,500 times each, six tokens at a time: how often each token came against the odds the model states
  ([law-check.py](benchmarks/radiance-213/law-check.py)): p = 0.20 (a small p would mean drafting changes what the model writes).
- **Writing agrees with reading.** The odds stated while writing with drafts against those stated when the same text is read back: KLD 0.0042 over 6,914 positions, with the same top token at 98.5%, less than
  the model's distance from BF16.
- **Images, two tool calls in one reply, thinking at none, low, medium and high** work.
- **Recall:** all five facts hidden in 119K and in 237K tokens.
- **Twelve minutes of mixed coding traffic**, one to four sessions at once: 249 requests, no error, no freeze. With several long sessions at once a long new prompt waits its turn, 65 s to the first token
  at worst.
- **Through the router:** ([its results](benchmarks/radiance-213/router-20261225/gemma4-12B-radiance-i8g-256k/)): asked for by an old name, it loads and answers in 4.4 s. 200 tok/s on three sets of saved coding turns,
  226 in the standard test, follow-ups start in 0.19 to 0.24 s. Images, tool calls, thinking levels and the five facts (239K tokens) as above, and six spoken words were heard right.

**Near the end of the window, after a while of short conversations** (the order in which the first version fell to 57 tok/s), six sampled replies on the same 237K tokens: 66 tok/s against 65 in the setup before
(+2%, 95% interval -4 to +8), and 0.8 s to the first token of a follow-up instead of 1.2.

**Not run:** the coding tasks of [agent-eval.md](agent-eval.md), and sound beyond those six words.

## Trade-offs

- int8 on Radiance is the fastest way to run this model here by a wide margin, at a drift that is still small.
- **In the router from 2026-12-11 to 31** as `gemma4-12B-radiance-i8g-256k` ([its last config](benchmarks/radiance-213/gem-preset-20261231.yaml),
  started by radiance-child.py like the Qwen4 IQ6R; loaded in ~30 s, in 5 s since 2026-12-25; switches with the Qwen4 preset both ways). The
  llama.cpp BF16 preset and its files were deleted; its name routes to the Radiance preset. Checked through the router:
  thinking is on by default (`reasoning_effort: none` or `enable_thinking: false` turns it off) and an image is
  described correctly.
- Radiance 2.9.0 was released on 2026-12-10; these runs are on 2.8.0.
