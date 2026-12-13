# Inkling 2 Mini on Radiance against llama.cpp

2026-12-10. [Radiance](https://codeberg.org/StillDeadcode/radiance) 2.8 (Docker `stilldeadcode/radiance:latest`)
serving Inkling 2 Mini, against the router's llama.cpp build serving unsloth's UD-Q8_K_XL ([its other results](benchmarks/inkling-2-mini-UD-Q8_K_XL/)). Same PC, same R9700,
timed from the client with [engine-bench.py](benchmarks/radiance-q6/engine-bench.py). Scripts and raw output are in
[benchmarks/inkling-radiance](benchmarks/inkling-radiance/).

**Summary:** Radiance's IQ4R-V4 is 3.2x llama.cpp's decode on one card with its drafter (199 against 62 tok/s), 4.3x on
both cards (269), and 7-8x on prefill. But it is a ~4-bit file against an ~8-bit one, and drifts about 5x as far from
BF16 (KLD 0.0072 against 0.0014; same top token 97.5% against 98.9%). The int8 Radiance build, the like-for-like one,
does not load in any Radiance release. Built from the pull request it was made with (2026-12-12, [below](#the-int8-build-on-the-tree-it-was-made-with)), it does: KLD
0.0020, near llama.cpp's Q8, at 125 tok/s on one card with its DSpark drafter (94 without), 177 on both, and the same
prefill as the IQ4R. A file converted here for the current release ([below](#a-near-int8-file-for-the-current-release)), int8
attention with 6-bit experts and DFlash2, gets close to both: KLD 0.0027 at 164 tok/s on one card and 230 on both.

**Download:** the 6-bit file (int8 attention, 6-bit experts, DFlash2, vision; 20.55 GiB) is on Hugging Face as
[kr4ckhe4d/inkling-2-mini-i8-u6e-dflash2-radiance](https://huggingface.co/kr4ckhe4d/inkling-2-mini-i8-u6e-dflash2-radiance), with its recipe
and a config to run it (uploaded 2026-12-13; all the quants built here are on the [landing page](https://huggingface.co/spaces/kr4ckhe4d/research)).

## Which Radiance file

There are two Radiance builds of Inkling on Hugging Face:

- **gostar77/inkling2-mini-i8-dspark-radiance**: an int8 trunk with the release's NVFP4 experts as stored, plus
  Inkling's own DSpark drafter (`mtp.safetensors`). 17.8 GiB. Its card claims KL 0.0033 against the bf16 weights.
  It **does not load**. The container names its drafter `draft.model_type inkling2_dspark`, and the `inkling2` plugin
  refuses that by name at startup, even with drafting off (`arch/inkling2/inkling2.cpp`: "is not served; convert the
  model with incoai's DFlash2 drafter"). DSpark serving was committed on 2026-11-24 (`17b556d9`) and the 2.3.0
  release two days later added the refusal, so the card's "supported in upstream Radiance 2.3.0+" does not hold.
  Tested on the 2.8.0 and 2.3.0 images: both stop with `rad_arch_declare returned unsupported`. Patching the refusal
  out of 2.8.0's plugin gets past it, and then 2.8.0 refuses the NVFP4 experts. A local build of `17b556d9` loads
  the drafter but declares the attention linears bf16 and refuses the file's int8 ones. What serves it is the tree
  its card names, Codeberg PRs #584-#586 (2026-11-23): see
  [the int8 build on the tree it was made with](#the-int8-build-on-the-tree-it-was-made-with).
- **StillDeadcode/inkling-2-mini-iq4r-v4**: IQ4R (~4-bit) with incoai's DFlash2 drafter. 14.4 GiB. This is the one
  Radiance serves, and the one measured here. Its card gives KL 0.0066 and 97.6% top-1 against the release's weights.

## Speed

All at 128K context, greedy, `reasoning_effort` 0 (the router preset's default), 4 sequences.

- llama.cpp: the router preset's settings on the R9700: f16 KV, `-ub 512`, no drafter (llama.cpp has none for
  Inkling). `-np 1` for the single-stream tests, `-np 4` for streams.
- Radiance: bf16 KV, `kernels: libr4d`, vision tower in RAM, no prefix cache. DFlash2 drafts up to 7 tokens on an
  adaptive window (`num-speculative-tokens: 7`, `draft-window: adaptive`, the card's settings).
  - One card: the R9700.
  - Both cards: `tp: 2` over the RX 9070 XT and the R9700.

| | llama.cpp Q8, R9700 | Radiance, R9700, no drafter | Radiance, R9700, DFlash2 | Radiance, both cards, DFlash2 |
|---|---:|---:|---:|---:|
| decode, 4 prompts x 2 (tok/s) | 62.1 | 92.1 | 198.7 | 268.7 |
| prefill ~2K / ~8K (tok/s) | 852 / 847 | 6,667 / 6,384 | 5,986 / 6,574 | 8,195 / 9,165 |
| prefill ~32K / ~64K (tok/s) | 766 / 671 | 5,825 / 5,083 | 5,836 / 5,104 | 8,364 / 7,593 |
| ~64K prompt, time to first token | 96.1 s | 12.5 s | 12.4 s | 8.3 s |
| decode after ~2K / ~32K / ~64K | 60.4 / 54.7 / 50.2 | 63.9 / 57.3 / 52.5 | 140.8 / 103.5 / 93.9 | 216.0 / 154.4 / 139.3 |
| 1 / 2 / 4 streams, total (tok/s) | 60.4 / 77.4 / 79.3 | 91.0 / 152.7 / 230.0 | 165.5 / 285.6 / 349.3 | 222.2 / 400.7 / 542.1 |
| VRAM | 29.4 GB | 31.4 GB | 31.6 GB | 14.9 + 15.3 GB |
| locked RAM | none | 4.8 GiB | 4.9 GiB | 5.4 GiB |

- **The drafter depends on the text.** On one card it decoded code and a proof at 274-287 tok/s, an explanation at
  164-172, and a story at 144-145. On both cards: 357-406, 216-228 and 192-197.
- **Each depth point is one 256-token reply**, so it moves with how well that reply drafts.
- **Without the drafter, Radiance decodes about as fast as llama.cpp once the prompt is long** (52.5 against 50.2
  tok/s at ~64K). Its decode lead at short prompts (92 against 62) is partly the smaller file.
- **Radiance's prefill is 7-8x llama.cpp's** at every length on one card, and about 11x on both cards at ~64K.

## Quality

Measured with [chat-kld.py](benchmarks/chat-kld.py) against a BF16 reference:

- The reference is ggml-org's `Inkling-2-Mini-BF16.gguf` (48.6 GiB). It ran on a Modal H200 with upstream llama.cpp
  ([modal_chatref.py](benchmarks/modal_chatref.py); $0.64 including the download; the volume was deleted afterwards).
- It answered 32 chat prompts greedily with `reasoning_effort` 0, and each file was then teacher-forced on those
  answers.
- Top-20 logprobs, since Radiance returns at most 20 alternatives.
- Radiance was scored with its drafter off.

| against BF16, 5,000 positions | mean KLD | median | 99th pct | same top token |
|---|---:|---:|---:|---:|
| llama.cpp UD-Q8_K_XL | 0.00135 ± 0.00006 | 0.00008 | 0.019 | 98.88% |
| Radiance IQ4R-V4 | 0.00717 ± 0.00025 | 0.00075 | 0.084 | 97.50% |

The IQ4R-V4's 0.0072 matches its card's 0.0066 (a different corpus, and a reference with the release's NVFP4 experts
rather than BF16).

## The int8 build on the tree it was made with

2026-12-12. The card says its support was developed in Codeberg PRs #584, #585 and #586. They are stacked, so #586
(`33c0c4d9`) holds all three: int8 attention linears (`i8a8h`), the release's NVFP4 experts read against int8
activations (`nvfp4a8i8`, `libr4d/r4d_moe_nvfp4.hip`) and the DSpark drafter. It was never released in that form.

- **The image** ([dspark-build/build.sh](benchmarks/inkling-radiance/dspark-build/build.sh)): the PR's own Dockerfile
  with ROCm 10.1 and its rebuilt LLVM, gfx1201 only. It reports itself as radiance 2.2.0.
  - The host test stage is skipped.
  - The test suite is not built (`-DRAD_BUILD_TESTS=OFF`): the PR's `r4d_attn_rel.hip` does not compile in the CPU
    emulator tests (an unknown `__noinline__`, then inline asm asking x86 for 24 vector registers). The image ships
    no test binaries, so this does not change what it serves.
  - Needs `docker buildx`, installed as a user plugin. About 30 minutes on this PC.
- **The settings** are the IQ4R runs' (bf16 KV, 128K, 4 sequences), with DSpark at 7 tokens on an adaptive window.
- **Requests:** this tree takes `reasoning_effort` at the top level only as a string. Inkling thinks briefly under
  every setting; `chat_template_kwargs: {"reasoning_effort": 0}`, which engine-bench sends, is the one that shortens
  it, as on llama.cpp.

| | int8, R9700, no drafter | int8, R9700, DSpark | int8, both cards, DSpark |
|---|---:|---:|---:|
| decode, 4 prompts x 2 (tok/s) | 94.3 | 125.0 | 177.4 |
| prefill ~2K / ~8K (tok/s) | 6,664 / 6,520 | 6,827 / 6,306 | 9,622 / 9,260 |
| prefill ~32K / ~64K (tok/s) | 5,768 / 5,041 | 5,768 / 5,051 | 8,510 / 7,729 |
| ~64K prompt, time to first token | 12.6 s | 12.7 s | 8.2 s |
| decode after ~2K / ~32K / ~64K | 64.9 / 58.1 / 53.1 | 91.1 / 86.9 / 74.7 | 142.8 / 115.2 / 135.4 |
| 1 / 2 / 4 streams, total (tok/s) | 93.2 / 140.2 / 197.9 | 110.7 / 176.8 / 197.8 | 164.8 / 250.3 / 289.3 |
| VRAM | 31.5 GB | 31.5 GB | 14.7 + 15.3 GB |
| locked RAM | none | none | none |

- **Without a drafter it matches the IQ4R** (94.3 against 92.1 tok/s) and prefills the same, so the int8 weights
  cost nothing at decode on this card.
- **DSpark adds far less than DFlash2:** +33% on one card, where DFlash2 adds +116% to the IQ4R (125 against 199
  tok/s drafted); on both cards 177 against 269. By text, on one card: code and the proof 153-156 tok/s, the explanation 111-114, the story 91-93 (no gain).
- **At 4 streams the drafter adds nothing** (197.8 against 197.9 without).

| against BF16, 5,000 positions | mean KLD | median | 99th pct | same top token |
|---|---:|---:|---:|---:|
| Radiance int8 + NVFP4 experts (PR #586) | 0.00201 ± 0.00008 | 0.00016 | 0.025 | 98.62% |

Scored as the others (drafter off). 0.0020 is 1.5x llama.cpp Q8's 0.00135 and less than a third of the IQ4R's
0.0072; the card's 0.0033 used a reference with the release's NVFP4 experts.

## A near-int8 file for the current release

2026-12-12. 2.9.0 serves the experts only as IQR or bf16, so the int8 build cannot be patched onto it: the NVFP4
kernel and DSpark were removed, not left behind. Instead [convert/convert-u6.sh](benchmarks/inkling-radiance/convert/convert-u6.sh)
converts the release with 2.9.0's own `rad-convert`:

- **Attention and head:** rotated int8, gostar77's rules.
- **Experts:** 6-bit IQR, the trellis form IQ4R-V4 uses at 4 bits ([trial-u6.recipe](benchmarks/inkling-radiance/convert/trial-u6.recipe)).
  No calibration: GPTQ without Hessians. The release's experts are themselves 4-bit (NVFP4), so 6 bits stay close.
- **Drafter:** incoai's DFlash2, at the IQ4R-V4 recipe's rules. Text only: the vision tower was not added
  (`rad-convert --add-vision` would).
- **Conversion:** 22 minutes on both cards (`--gpus 0,1`), 19.96 GiB. rad-convert's relative error: int8 linears
  0.63%, experts 2.2%, drafter 7-10%.
- **Serving:** the same settings as the IQ4R runs; the vision tower line dropped.

| | 6-bit experts, R9700, no drafter | R9700, DFlash2 | both cards, DFlash2 |
|---|---:|---:|---:|
| decode, 4 prompts x 2 (tok/s) | 84.3 | 163.7 | 229.5 |
| prefill ~2K / ~8K (tok/s) | 6,080 / 6,068 | 6,305 / 5,863 | 8,838 / 8,641 |
| prefill ~32K / ~64K (tok/s) | 5,423 / 4,764 | 5,432 / 4,771 | 7,951 / 7,256 |
| ~64K prompt, time to first token | 13.6 s | 13.3 s | 8.7 s |
| decode after ~2K / ~32K / ~64K | 60.0 / 54.5 / 49.9 | 135.8 / 99.3 / 86.1 | 208.0 / 144.7 / 118.7 |
| 1 / 2 / 4 streams, total (tok/s) | 83.4 / 132.2 / 181.0 | 131.6 / 231.5 / 282.7 | 205.8 / 320.1 / 416.5 |
| VRAM | 31.5 GB | 31.5 GB | 14.7 + 15.3 GB |
| locked RAM | 4.6 GiB | 4.7 GiB | 4.6 GiB |

| against BF16, 5,000 positions | mean KLD | median | 99th pct | same top token |
|---|---:|---:|---:|---:|
| Radiance 2.9, int8 + 6-bit experts | 0.00272 ± 0.00010 | 0.00021 | 0.035 | 98.62% |

- **Quality:** 0.0027, between the int8 build's 0.0020 and the Q8's 0.0014 on one side and the IQ4R's 0.0072 on the
  other. It picks BF16's top token as often as the int8 build (98.62%).
- **Speed:** DFlash2 nearly doubles it on one card (84 to 164 tok/s), so it decodes 31% faster than the int8 build
  with DSpark and 2.6x llama.cpp. By text on one card: code and the proof 220-235, the explanation 142-144, the
  story 115-118. It is 18% slower than the IQ4R (199) and 15% slower on both cards (230 against 269).
- **Without a drafter** it is a little slower than the IQ4R or the int8 build (84 against 92-94): six bits are more
  bytes per expert than four.

**On the router since 2026-12-12** as `inkling-2-mini-radiance-u6e-128k` ([radiance/inkling2-mini-u6e.yaml](radiance/inkling2-mini-u6e.yaml)),
with the vision tower added (`rad-convert --add-vision`, 22.1 GB), replacing the llama.cpp Q8 presets, whose names
route to it. Through the router it answers text, a two-colour picture ("Left is red, right is blue.") and the effort
levels. The Q8 GGUF, the IQ4R-V4 and the int8 .rad were deleted that day.
Later that day the preset moved to both cards (`tp: 2`, `tp-wire: exact`): 230.9 tok/s through the router against
163.7 on the R9700 alone. The KV cache then holds 1.7 full 128K sessions instead of 2.5, since the 16 GB card sets
each card's share.

## Trade-offs

- **For speed, Radiance's IQ4R-V4 is far ahead:**
  - 3-4x the decode with DFlash2.
  - A 64K prompt read in 8-12 s instead of 96 s.
  - 542 tok/s total over 4 streams on both cards, against 79.
- **The 6-bit file on 2.9.0 is the practical middle:** KLD 0.0027 (2.6x closer to BF16 than the IQ4R) at 164 tok/s
  on one card, on the release the router runs.
- **The int8 build sits between them:** close to the Q8's fidelity (0.0020 against 0.0014) at 1.5x its decode
  without a drafter and 2x with DSpark, with Radiance's prefill. But it only runs on an unreleased tree that the
  router's 2.9.0 cannot serve, and with drafters on it is 37% slower than the IQ4R on one card.
- **For fidelity, llama.cpp's Q8 is the closer file.** 5x lower KLD, and on 1.4 points more positions it picks the
  same top token as BF16. Whether 0.007 matters depends on the task; llama.cpp's own ~4-bit Qwen4 files sit at
  0.05 on this test.
- **Not compared here:**
  - llama.cpp at ~4 bits (unsloth's UD-IQ4_XS, 14.7 GiB), which would put the files on equal footing.
  - Radiance's int8 KV cache (`kv-cache-dtype: i8`, the card's setting); these runs used bf16 KV.
