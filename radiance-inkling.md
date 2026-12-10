# Inkling 2 Mini on Radiance against llama.cpp

2026-12-10. [Radiance](https://codeberg.org/StillDeadcode/radiance) 2.8 (Docker `stilldeadcode/radiance:latest`)
serving Inkling 2 Mini, against the router's llama.cpp build serving unsloth's UD-Q8_K_XL ([its other results](benchmarks/inkling-2-mini-UD-Q8_K_XL/)). Same PC, same R9700,
timed from the client with [engine-bench.py](benchmarks/radiance-q6/engine-bench.py). Scripts and raw output are in
[benchmarks/inkling-radiance](benchmarks/inkling-radiance/).

**Summary:** Radiance's IQ4R-V4 is 3.2x llama.cpp's decode on one card with its drafter (199 against 62 tok/s), 4.3x on
both cards (269), and 7-8x on prefill. But it is a ~4-bit file against an ~8-bit one, and drifts about 5x as far from
BF16 (KLD 0.0072 against 0.0014; same top token 97.5% against 98.9%). The int8 Radiance build, the like-for-like one,
does not load in any Radiance release.

## Which Radiance file

There are two Radiance builds of Inkling on Hugging Face:

- **gostar77/inkling2-mini-i8-dspark-radiance**: an int8 trunk with the release's NVFP4 experts as stored, plus
  Inkling's own DSpark drafter (`mtp.safetensors`). 17.8 GiB. Its card claims KL 0.0033 against the bf16 weights.
  It **does not load**. The container names its drafter `draft.model_type inkling2_dspark`, and the `inkling2` plugin
  refuses that by name at startup, even with drafting off (`arch/inkling2/inkling2.cpp`: "is not served; convert the
  model with incoai's DFlash2 drafter"). DSpark serving was committed on 2026-11-24 (`17b556d9`) and the 2.3.0
  release two days later added the refusal, so the card's "supported in upstream Radiance 2.3.0+" does not hold.
  Tested on the 2.8.0 and 2.3.0 images: both stop with `rad_arch_declare returned unsupported`. Running it would need
  a Radiance build from between those two commits, or the check patched out.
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

## Trade-offs

- **For speed, Radiance's IQ4R-V4 is far ahead:**
  - 3-4x the decode with DFlash2.
  - A 64K prompt read in 8-12 s instead of 96 s.
  - 542 tok/s total over 4 streams on both cards, against 79.
- **For fidelity, llama.cpp's Q8 is the closer file.** 5x lower KLD, and on 1.4 points more positions it picks the
  same top token as BF16. Whether 0.007 matters depends on the task; llama.cpp's own ~4-bit Qwen4 files sit at
  0.05 on this test.
- **Not compared here:**
  - llama.cpp at ~4 bits (unsloth's UD-IQ4_XS, 14.7 GiB), which would put the files on equal footing.
  - Radiance's int8 KV cache (`kv-cache-dtype: i8`, the card's setting); these runs used bf16 KV.
