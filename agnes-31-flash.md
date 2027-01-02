# Agnes 3.1 Flash: a longer Qwen4 that codes worse (2027-01-02)

Agnes-AI released Agnes 3.1 Flash and Pro on 2026-12-31. This page tests Flash against the Qwen4-35B-A3B that this PC runs every day. Flash was converted to 6 bits the same way, on the same two cards
(RX 9070 XT and R9700) and the same engine, Radiance 2.13.0. It was tested only: it is not on the router, and its files were deleted afterwards.

**Result: keep Qwen4.** Flash passed 39 of 63 coding runs (62%) where Qwen4 passes 49 (78%) on the same setup, and it writes 16% slower. In six runs it reported the work as done when it wasn't; Qwen4 did that twice.
In the DeepSeek harness the two are level, with Qwen4 one run ahead in each mode. Nothing in these tests is a reason to switch.

| | Agnes 3.1 Flash | Qwen4-35B-A3B |
|---|---:|---:|
| Coding runs passed, thinking off | 39/63 (62%) | **49/63 (78%)** |
| Right when it says "done" | 30/36 | 35/37 |
| Coding tasks passed in the DeepSeek harness, normal tool calls | 14/16 | 15/16 |
| ... with calls made from code | 15/16 | 16/16 |
| Writing speed | 305 tok/s | 363 tok/s |
| Reading speed, ~30K / ~110K tokens | 9,900 / 8,500 tok/s | 13,400 / 11,300 tok/s |
| Loss from the 6-bit conversion (chat KLD, each against its own BF16) | 0.023 | 0.028 |
| File | 57.6 GB | 52.0 GB |

## What Flash is

The model card does not say so, but the weights do: **Flash is a fine-tune of Qwen4-35B-A3B with one block of four layers run three times**.

![Qwen4's 40 layers above Flash's 48: the same layers in the same order, with layers 16 to 19 repeated twice more in Flash](benchmarks/agnes-31-flash/layers.png)

- Every tensor sampled from Flash matches Qwen4's at a cosine of 0.998 to 1.0.
- Flash has 48 layers to Qwen4's 40. Its layers 28-47 are Qwen4's 20-39. In the samples compared, layers 20-23 and 24-27 are bit-for-bit copies of 16-19, with their outputs scaled by a third.
- The 20B n-gram table is Qwen4's. 120 of its 128 parts are identical files, and 64 spots sampled in the packed table matched, so Flash reads the copy Qwen4 already has on the NVMe.
- Tensor names and architecture are the same, so renaming the config (davetha's `agnes_fixcfg.py`) is enough for Radiance to convert it.

Pro (147B, plus a 51B table) was skipped: the smallest GGUF found needs ~51 GB at a 64K window, more than the two cards hold.

## Coding: 63 runs in the small loop

The same 21 tasks, three times each, as every model in [agent-eval.md](agent-eval.md), thinking off. The Qwen4 row there was measured on llama.cpp in December, so Qwen4 was run again on today's Radiance setup.

| | runs pass | tasks passed all 3 runs | false claims | correct when it says "done" | synthetic / real | turn limit | turns / run | median wall / run | tokens / run |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Agnes 3.1 Flash IQ6R** | 39/63 (62%) | 5/21 | 6 | 30/36 (83%) | 22/30 / 17/33 | 27 | 31.0 | 21 s | 6.0K |
| **Qwen4-35B-A3B IQ6R, the router's setup** | **49/63 (78%)** | 13/21 | 2 | 35/37 (95%) | 28/30 / 21/33 | 26 | 31.6 | 19 s | 6.3K |
| Qwen4-35B-A3B Q6, llama.cpp (December) | 50/63 (79%) | 13/21 | 0 | 38/38 (100%) | 29/30 / 21/33 | 25 | 31.0 | 84 s | 6.7K |

- **How sure:** against the new Qwen4 runs alone the gap could still be chance (Fisher p = 0.08). Against both Qwen4 sets together (99 of 126) it is p = 0.02.
- **Flash is less steady.** It solved 5 of the 21 tasks all three times, Qwen4 13. It lost runs on small tasks that Qwen4 gets right every time, such as `dst-scheduler` (1 of 3) and `logsum-date-filter` (2 of 3).
- **Its six false claims:** five fixes failed the hidden tests. The sixth fix was right, but it had edited a test file the task said to leave alone.
- **Malformed tool calls:** none in 2,345 (Qwen4: none in 2,264). A search of Flash's commands for downloads or installed copies of the fixes found nothing.
- **Times are medians because a few runs sat in hung commands.** One Qwen4 run took 27 minutes: its own check script never ended and was cut off at 2 minutes each time. Qwen4's rounds 2 and 3 were run beside that round,
  so its times are slightly high.
- **Not tested: thinking on.** Qwen4 already solves all 24 runs of the eight hardest tasks that way, so that test could only have shown Flash to be level or worse.

## Tool calls in the DeepSeek harness

An early user reported failing tool calls with Flash in DeepSeek's coding agent (dsh), worse than Qwen4's. Eight of the synthetic tasks were run there twice in each of its two modes, for both models, four at a time and graded
by the same hidden tests ([harness.py](benchmarks/agnes-31-flash/harness.py)).

| 16 runs each | Flash passed | Qwen4 passed | Flash, failed calls | Qwen4, failed calls |
|---|---:|---:|---:|---:|
| Normal tool calls | 14 | 15 | 6 of 287 (2%) | 3 of 278 (1%) |
| Calls made from code (the model writes JavaScript) | 15 | 16 | 38 of 530 (7%) | 32 of 325 (10%) |

**The complaint did not show up here as a difference between the two models.** Calls do fail in the code mode, about as often for both. Flash's failures in the second round (the first round's logs were overwritten) were Python written
where JavaScript was expected, and patches that did not match the file. In one run it sent nearly the same broken patch 14 times before trying something else, and still finished the task. Flash failed `slow-dedupe` in both
rounds of the normal mode, once at the 10-minute limit.

## Speed, memory, long texts, pictures

| Radiance, 6 bits, 256K window, both cards | Flash | Qwen4 |
|---|---:|---:|
| Writing, standard test | 305 tok/s | 363 |
| Writing after ~30K / ~110K tokens | 275 / 264 | 359 / 344 |
| 1 / 2 / 4 requests at once, total | 216 / 433 / 454 | 290 / 573 / 569 |

Flash writes at 84% of Qwen4's speed, which is what eight more layers predict (40/48 = 83%). It found 5 of 5 planted facts at both 118K and 237K tokens, and wrote a summary at 214 tok/s after the longer one. It read the
probe picture correctly and made two tool calls in one turn. It uses ~15 GiB on each card and locks 46 GiB of RAM.

## How it was built

- **Recipe:** the one stored in the router's Qwen4 file, with the layer numbers moved up: 6-bit experts, 8-bit trunk, both calibrated; the 50 experts that recipe protects at BF16; 8-bit drafter
  ([make-recipe.py](benchmarks/agnes-31-flash/make-recipe.py)).
- **Calibration:** 481 no_robots chats in Flash's own template, 262,739 tokens, recorded on the BF16 model. One small matrix in layers 0 and 1 (the shared expert's input) was rounded without it.
- **Time:** the conversion took 63 minutes, the calibration recording 11.
- **KLD:** 32 chats against Flash's BF16 file, 4,141 positions: mean 0.0226 +/- 0.0019, same top token 97.0%. Qwen4's 0.028 (95.8%) used a reference from llama.cpp, so the two say "converted equally well", not which model is better.

Scripts, configs and results: [benchmarks/agnes-31-flash/](benchmarks/agnes-31-flash/), coding runs in [agnes-3.1-flash-iq6r](benchmarks/agent-eval/results/agnes-3.1-flash-iq6r/summary.txt) and
[qwen4-35B-A3B-iq6r-fast](benchmarks/agent-eval/results/qwen4-35B-A3B-iq6r-fast/summary.txt).
