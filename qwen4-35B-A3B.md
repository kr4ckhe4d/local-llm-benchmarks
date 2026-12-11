# Qwen4-35B-A3B: 106 tok/s, 71 at 124K depth, and thinking that runs out of road

Measured 2026-12-04 on the two cards (R9700 + 9070 XT, 48,928 MiB), llama.cpp build 13009 (`7fc5e0a88`), the
router branch rebased the same day onto upstream `59b716523`, which brought in `74e7f4465 model: qwen4 (#33626)`.
File is `unsloth/Qwen4-35B-A3B-GGUF` **UD-Q6_K_XL**, both shards checked against the published sha256, plus
`mmproj-BF16.gguf` for vision. Raw output in
[`benchmarks/qwen4-35B-A3B-UD-Q6_K_XL/`](benchmarks/qwen4-35B-A3B-UD-Q6_K_XL/).

**Verdict: adopted, thinking off unless the client asks.** It generates at **105.8 tok/s** with its built-in MTP head and
an f16 KV cache, and keeps **71.3 tok/s with 124K of context filled**. That is 67% of its empty speed, and no model measured here
before kept more than 51%. 128K and 256K both fit with room to spare. Vision works. The weak point is thinking at the
template's default effort (`high`): every answer it finished was correct, but 2 of 7 small coding tasks ran past
30,000 tokens without answering, in both runs.

Presets: `qwen4-35B-A3B-q6-vision-128k` and `-256k` in [`models-preset.ini`](models-preset.ini) until 2026-12-11, when they and
the UD-Q6_K_XL and Q8_0 files were removed; the router serves Qwen4 as `qwen4-35B-A3B-radiance-iq6r-128k` ([radiance-qwen4.md](radiance-qwen4.md)),
which also answers to these names.

---

## What the model is

| | |
|---|---|
| Parameters | 35B total, ~3B active; plus a 20B n-gram embedding ("Engram") table and a 2B MTP layer |
| Layers | 40: 10 x (3 Gated DeltaNet + 1 sparse attention), each followed by MoE |
| MoE | 256 experts, 8 routed + 1 shared, expert width 512 |
| Sparse attention | 16 Q / 2 KV heads x 256; an indexer picks at most 2,048 tokens (512 blocks) per query |
| Engram | bigram/trigram embeddings looked up at layer 2; 10M rows |
| Context | 1,048,576 native |
| Vision | 27-layer encoder; the GGUF projector is `qwen3vl_merger`, already in llama.cpp |

The Unsloth GGUF has two shards. `-00001` is the model (30.5 GB at UD-Q6_K_XL, with the MTP head). `-00002` is the
Engram table (Q8_0, 21.8 GB), meant to stay on the SSD and be read on demand.

## Loading it

```
llama-server -m UD-Q6_K_XL/Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf --mmproj mmproj-BF16.gguf \
  --load-mode dio --lazy-mode on -ot per_layer_token_embd=CPU -ngl all --fit off \
  -c 131072 -fa on -ctk q8_0 -ctv q8_0 -ub 1024 -b 2048 -np 1 \
  --spec-type draft-mtp --spec-draft-n-max 2
```

- `--lazy-mode on -ot per_layer_token_embd=CPU` keeps the Engram table out of VRAM and out of RAM until it is read.
  With it, free RAM never fell below 26 GiB on this 30 GiB box.
- **Use `dio`, not the `mmap` Unsloth's guide shows.** Under a 24 GB cgroup cap (the safety cap from the big-load
  OOMs), mmap took **12 minutes** to load: page cache counts against the cap, so the 30 GB of weights thrashed.
  `dio` with `--lazy-mode on` loads in **6 s**.
- With no `-ngl`, llama.cpp's default `--fit on` still put every layer on the GPUs here. The preset says
  `fit = off` anyway, so the placement does not depend on the fit estimate.

## Speed

700-token probe from `throughput-test.py`, temp 0.0, n=3, ctx 32768, q8_0 KV, `-ub 1024`.

| MTP | prompt | generation | draft acceptance |
|---|---|---|---|
| none | 472.78 +/- 8.24 | 59.77 +/- 0.21 | — |
| n-max 1 | 442.69 +/- 13.22 | 87.05 +/- 0.63 | 95.0% |
| **n-max 2** | 418.84 +/- 18.98 | **101.72 +/- 0.35** | 76.9% |
| n-max 3 | 453.64 +/- 5.40 | 93.89 +/- 0.52 | 55.6% |

Depth 2 is best, as Unsloth found on an RTX 5090. The MTP head is inside the model shard, so there is no separate
drafter file.

**At real depth**, one 123,903-token prompt (`--depth 116000`; the filler is calibrated for another tokenizer, and
`--depth 125000` came to 133,503 Qwen4 tokens), n=2, MTP n-max 2:

| | prefill | generation at depth | draft |
|---|---|---|---|
| `-ub 512` | 2,175.97 +/- 0.56 | 61.60 +/- 0.63 | 79.5% |
| **`-ub 1024`** | **2,241.38 +/- 0.98** | 61.31 +/- 0.50 | 78.7% |

The sweep with the 128K preset's flags (`-ub 1024`), n=2 per depth
([`depth-throughput.txt`](benchmarks/qwen4-35B-A3B-UD-Q6_K_XL/depth-throughput.txt)):

| Tokens in context | prefill | generation | draft |
|---|---|---|---|
| 65 | 455 | 101.70 | 77.1% |
| 16,863 | 3,755 | 90.11 | 74.1% |
| 34,463 | 3,414 | 85.07 | 77.2% |
| 69,663 | 2,833 | 73.72 | 78.3% |
| 123,903 | 2,242 | 61.43 | 78.7% |

Generation falls steadily, about 3 tok/s per 10K tokens, while draft acceptance holds. The sparse attention reads at
most 2,048 tokens, but the indexer that picks them still scores every cached block.

Against the 128K-depth table in [r9700+rx9070.md](r9700+rx9070.md) (b11434, 2026-10-07):

| Model | Empty | At ~128K depth | Kept | Prefill at depth |
|---|---|---|---|---|
| **Qwen4-35B-A3B UD-Q6_K_XL + MTP, f16 KV** (preset) | **105.8** | **71.3** | **67%** | 2,262 |
| Qwen4-35B-A3B UD-Q6_K_XL + MTP, q8_0 KV | 101.7 | 61.3 | 61% | 2,241 |
| Gemma 4 26B-A4B Q4 | 143.4 | 52.7 | 37% | 1,203 |
| Laguna 33B-A3B Q4 | 89.7 | 40.8 | 46% | 2,997 |
| Qwen3.6-35B-A3B UD-Q6_K | 73.7 | 37.5 | 51% | **3,462** |
| Qwen3.8-27B IQ4_XS + MTP | 71.4 | 27.3 | 38% | 1,014 |
| Qwen3.8-27B UD-Q6_K + MTP | 56.8 | 21.9 | 38% | 760 |

Its generation at depth is the best measured here, which fits attention that reads a fixed 2,048 tokens. Prefill
is 35% slower than Qwen3.6's: a 124K prompt takes ~55 s against ~36 s. The older rows are from an older llama.cpp.

It is also quiet. During generation the R9700 drew 183 of its 300 W and the 9070 XT 37 W (12% busy). About 3B active
parameters per token is roughly a tenth of what dense Qwen3.8-27B moves, and that one held both cards at their cap.

## Fit

`fit.sh`, MTP n-max 2, q8_0 KV, mmproj loaded, MiB.

| ctx | ub | model | peak | free | tightest card |
|---|---|---|---|---|---|
| 32,768 | 1024 | 32,087 | 32,911 | 16,017 | 9070 XT 3,963 |
| 32,768 | 512 | 31,652 | 32,476 | 16,452 | 9070 XT 4,137 |
| **131,072** | **1024** | 35,005 | 35,829 | 13,099 | 9070 XT **3,049** |
| 131,072 | 512 | 34,104 | 34,928 | 14,000 | 9070 XT 3,375 |
| 262,144 | 1024 | 40,165 | 40,989 | 7,939 | 9070 XT 1,801 |
| **262,144** | **512** | 37,366 | 38,190 | 10,738 | 9070 XT **2,365** |

32K to 256K costs 5.7 GB. The 128K preset takes `-ub 1024` (+3% prefill at depth for 0.9 GB). The 256K preset takes
512, because 1024 would leave 1.8 GB on the 9070 XT. 1M was not tried.

With f16 KV (the presets since the speed screen below) the 9070 XT keeps 2,874 MiB at 128K and 1,995 MiB at 256K
([`fit-f16.txt`](benchmarks/qwen4-35B-A3B-UD-Q6_K_XL/fit-f16.txt)).

## Faster without losing quality

What the earlier speed work on Qwen3.8-27B found, tried on this model. All four on the same server build, 128K
context, `-ub 1024`, MTP; empty n=2, 123,903 tokens of depth n=1
([`speed-screen/`](benchmarks/qwen4-35B-A3B-UD-Q6_K_XL/speed-screen/)):

| Config | Empty | At 124K | Prefill at 124K | Output |
|---|---|---|---|---|
| layer split, q8_0 KV (the first preset) | 101.96 | 61.62 | 2,247 | — |
| `-sm tensor -ts 2,3`, q8_0 KV | 100.16 | 64.93 | 2,014 | same model, different summation order |
| **layer split, f16 KV** | **105.77** | **71.25** | 2,262 | closer to the unquantised model |
| layer split, q8_0, MTP n-max 3 + `--spec-draft-p-min 0.6` | 93.28 | 57.07 | 2,242 | identical (drafts are verified) |

- **f16 KV wins: +4% empty, +16% at depth, at no quality cost.** q8_0 was the repo default from the one-card
  days. With 10 attention layers the cache is small either way (+0.9 GB at 128K, +2.5 GB at 256K), and the
  attention kernels no longer dequantise it at each read, which is why the gain grows with depth.
- **`-sm tensor` does not carry over.** It gave Qwen3.8-27B +43-78% (dense-moe `docs/tensor_split.md`), because the
  27B reads ~20 GB of weights a token and the split lets both cards read at once. This model reads ~2.5 GB a token
  and is not bandwidth-bound: without MTP, 59.8 tok/s is ~150 GB/s of the cards' ~640 GB/s each. The per-layer
  exchange between the cards costs about what it saves, and prefill loses 10%.
- **Longer drafts with a confidence cutoff are slower**: depth 2 stays best.
- **Vulkan (RADV) is no faster** (2026-12-05, build 13038, same tree and preset flags, `vulkan-screen/`): 90.7 tok/s
  empty against ROCm's 106.1 (-14%), 73.2 at 124K against 71.1 (+3%, one run), prefill at depth 2,304 against
  2,262. The router stays on ROCm. RADV moved ~0.9 GB of the 9070 XT's allocations into GTT; free RAM never fell
  below 25.8 GB. The `lsfg-vk` frame-generation layer installed for games prints config errors into every Vulkan
  process; `DISABLE_LSFGVK=1` silences it.
- Not tried: lenient draft acceptance (+10-17% on the 27B) changes 1-6% of output tokens, so it fails the "no
  quality loss" bar; the drafter vocabulary shortlist needs upstream PR #31031, not in this build; the RDNA fork
  predates Qwen4.

What is left is per-token overhead, not bandwidth: the 9070 XT is 12% busy during generation. Fusing kernels took
Inkling-2-Mini from 31 to 62 tok/s ([inkling-2-mini-speedups.md](inkling-2-mini-speedups.md)) on the same kind of
problem. That is the next lever here, and the larger one.

## Vision and thinking switches

- A generated PNG (red circle, blue rectangle, the text "QWEN4 TEST 2026"): shapes, colours, positions and text all
  correct.
- `reasoning_effort` `off` / `low` / `high` all work per request. Under `switch-model.sh router nothink`, the
  normal mode, a request with no thinking field gets none: `thinking-check.py` 7/7 (it was 6/7 with the router
  started without `nothink`, because the preset's `low` then became the default).

## Code quality

`code-quality-test.py`: 7 stdlib functions written by the model, 50 hidden checks, `--max-tokens 30000`.

| Setting | Score | Clean | Tokens, 7 tasks | Time | Hit 30K, no answer |
|---|---|---|---|---|---|
| thinking off, temp 0 | 36/50 | 4/7 | — | ~1 min | — |
| effort high (default), temp 0 | 37/50 | 5/7 | 133,855 | 25.7 min | textwrap, csv_rows |
| effort high, temp 1.0 (Qwen's sampling) | 35/50 | 5/7 | 125,350 | 25.8 min | urljoin, textwrap |
| **effort low, temp 1.0** | 33/50 | 4/7 | **16,688** | **3.2 min** | none |

- **At `high`, every finished answer was right**: 72 of 72 checks across both runs. All lost points are tasks that
  ran out of tokens, and which tasks did so changed between runs. Unlike Nemotron Lightning (16/50 -> 35/50),
  temperature 1.0 did not stop it running long.
- **At `low`** it spent 414-4,593 tokens a task and made real mistakes (glob_match 0/8, csv_rows 1/7).
- Off scored at least as well as low (36 against 33), in about a third of the time.
- For scale: Qwen3.8-27B UD-Q6_K 43-44/50 thinking off, Qwen3.8-27B Q8_0 41/50, Inkling-2-Mini 41/50, Nemotron Bolt
  35/50 (39 thinking), Nemotron Lightning 27/50. One run per setting, so 2-3 checks apart is within noise.

So thinking stays off by default, which also scored best here (36/50). The router's `nothink` mode sets that, and it
outranks the preset. The preset's `reasoning_effort: low` and `reasoning-budget = 32768` only apply if the router is
started without `nothink`. Per request, the thinking patch gives `low` a 2K budget, under the 4.6K low used here at
most, and `high` none. For a hard
problem with time to spare, send `reasoning_effort: high` and a large `max_tokens`. Its finished answers were all
correct, but a task can cost 6 minutes and still not finish.

## Agentic coding (2026-12-05)

[`agent-eval`](agent-eval.md): 21 tasks (10 synthetic repos, 11 real bug fixes from click, tomlkit, sqlparse and
Python-Markdown), a sandboxed tool loop, hidden tests, 3 repeats, thinking off, one worker.

| Model | Runs pass | False claims | Real repos | Wall / run |
|---|---|---|---|---|
| **Qwen4-35B-A3B UD-Q6_K_XL** | **50/63 (79%)** | **0** | **21/33** | **96 s** |
| Inkling-2-Mini Q8 | 47/63 (75%) | 0 | 17/33 | 270 s |
| Qwen3.8-27B UD-Q6_K, tensor split | 47/63 (75%) | 4 | 20/33 | — |
| Qwen3.8-27B UD-Q6_K, layer split | 42/63 (67%) | 4 | 16/33 | 132 s |

The best score on that eval and the fastest, with every "done" correct (38 of 38). The one bad habit: 25 runs used
all 50 turns, because it keeps re-testing after the fix instead of finishing. It also built the
[Coast Road demo](https://covfefe.au/coast-road) unattended in Pi (22 sessions, 4.9 h).

This is the opposite of the code-quality ranking above, where it trails Qwen3.8-27B by 7-8 points. That test is one
greedy sample of 7 stdlib reimplementations, and one hung or timed-out task costs 8-9 points (this run's glob_match
timed out, 0/8). The agent eval is the better guide to how it codes in practice.

Since 2026-12-05 it is the default model for `pi-local.sh`, `claude-local.sh`, `aider-local.sh` and the Qwen Code
template.

## Quality against BF16 (KLD, 2026-12-10)

The BF16 weights (112.8 GB) do not fit this PC, so the reference logits were made on a rented H200 (141 GB, Modal
free credit, **$1.33 in all**) and every quant was scored at home against them. Protocol as
[`kld-test.sh`](benchmarks/kld-test.sh): wikitext-2 test, `-c 512`, 200 chunks (51,000 scored tokens). The H200 ran
upstream llama.cpp `aa16847d7` (the commit under the router branch) built for CUDA; the scores ran on the router build
with `GGML_CUDA_RDNA4_OFF=all`. Scripts and logs: [`benchmarks/qwen4-bf16-kld/`](benchmarks/qwen4-bf16-kld/).

| Quant | Size | Mean KLD | 99th pct KLD | Same top token | PPL (BF16 7.4716) |
|---|---|---|---|---|---|
| Q8_0 | 57 GB | 0.0258 ± 0.0003 | 0.284 | 93.58 ± 0.11% | 7.4425 |
| **UD-Q6_K_XL (served)** | 50 GB | **0.0276 ± 0.0004** | 0.291 | **93.27 ± 0.11%** | 7.4465 |
| UD-IQ4_XS | 31 GB | 0.0612 ± 0.0007 | 0.689 | 90.05 ± 0.13% | 7.4975 |

- **The served quant is nearly as close to BF16 as Q8_0**: 0.0276 against 0.0258, 0.3 points of top-token agreement.
  Q8_0 costs 7 GB more VRAM for that. UD-IQ4_XS more than doubles the KLD. Unsloth publishes 0.0375 for UD-Q4_K_XL,
  which falls between them.
- **This model is far more sensitive to quantisation than Qwen3.8-27B.** Its Q8_0 sits 0.026 from BF16, where
  Qwen3.8-27B's UD-Q6_K sat 0.002 (97.96% same top token). Every quant here, Q8_0 included, misses BF16's top token
  about once in 15.
- **Checked, not a backend artefact.** Q8_0 looked too far from BF16, so it was scored again on the H200 itself
  against a fresh CUDA BF16 base in the same container: **0.02556, 93.71%**, the same as on the R9700s (0.02580,
  93.58%). The ROCm build adds about 0.0002. The served build's own kernels (RDNA4 paths on) scored UD-Q6_K_XL
  bit for bit the same as with them off: they change only the 1- and 3-token decode passes.
- **The local Q8_0 is an older upload.** Its first shard no longer matches Hugging Face's sha256. The difference is
  only in layer 40, the MTP head, which perplexity does not use (every layer-39 tensor hashes the same), so the scores
  stand; MTP drafting with the newer file is untested.

Loading: UD-IQ4_XS loads with the script's defaults. UD-Q6_K_XL with the default mmap load sat 29 minutes at 27 GB
locked RSS (of 30) with both GPUs idle and was killed; it and Q8_0 load like the router preset (`-lm none -ot
per_layer_token_embd=CPU --fit off`) in a memory-capped scope, 80 s each.

## Not done yet

- MTP drafting with Unsloth's current Q8_0 / layer-40 files (the local Q8_0 predates the change).
- Claude Code with it at length (the agent eval and the Pi demo cover tool calling).
- Contexts past 256K.
- The post-rebase checks on the other models (Inkling KLD and llama-bench, the Qwen3.8 thinking check).
