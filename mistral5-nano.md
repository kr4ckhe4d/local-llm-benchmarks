# Mistral 5 Nano on the router (2026-12-19)

Mistral released Mistral 5 Nano as an open-weight preview on 2026-12-17: `mistralai/NemoChonk-Nano-95B-A7B-Preview`,
pretrained with NVIDIA through the Nemotron Coalition. This page covers getting it onto the router, and its speed,
long-context recall, vision and tool calls. It does not cover answer quality: no KLD (there is no BF16 GGUF to compare
against here) and no coding or agent evals (the Radiance build's are in [mistral5-nano-radiance.md](mistral5-nano-radiance.md#coding-at-effort-high-2026-12-23)).

**Summary.** The unsloth UD-Q8_K_XL build (54 GiB) runs on both cards with ~11-13 layers of experts in RAM. Through
the router it decodes **31.5 tok/s** (30.0 at 32K deep) and prefills **~690 tok/s**. Needle recall is 5/5 at 8K, 66K and
121K. Vision read the probe image correctly, and parallel tool calls came back well-formed. The separate MTP head did
not pay off. For scale, the 6B-active Qwen3.8-Flash-Next on Strata (IQ3_XXS) decodes ~91 tok/s, and the Radiance Qwen4 IQ6R 360.

## The model

| | |
|---|---|
| Parameters | 95.2B total, 6.7B active per token |
| Layers | 72 sublayers in 40 blocks (the GGUF's block count): GDP linear attention mixed with sparse attention (DSA, top 2,048 positions, one KV head, head size 256) |
| Experts | 512 routed (top 10, latent dim 768) + 1 shared, "shortcut" MoE; experts released in MXFP4 |
| Context | 1,048,576 native |
| Vision | text + image in (30-layer vision encoder) |
| Reasoning | effort `low` / `high` (default) / `max`; the chat template refuses any other value |
| Sampling (model card) | temperature 1.0, top-p 1.0, min-p 0.005 |
| License | Mistral 5 Ecosystem Open-Weight License (modified MIT; limits on model-as-a-service and on companies over $1B revenue) |

llama.cpp support: upstream `80ca635e1` (`#35028`, 2026-12-17) and the built-in MTP head `3ea58b123` (`#35052`,
2026-12-18). Still open upstream: tensor-parallel support (`#35165`) and a replay fix for the GDP layers' recurrent state
(`#35025`). The fork's router branch was rebased onto `e922afc6e` for this (see the 2026-12-19 entry in
[qwen4-llama-decode.md](qwen4-llama-decode.md)). Strata does not support the model. Radiance has since
2.11.0 (2026-12-19): with an uneven expert split across the two cards it runs ~4x faster than llama.cpp here, and ~6x faster with the
settings and the re-converted file of 2026-12-23: see [mistral5-nano-radiance.md](mistral5-nano-radiance.md).

## Files

`unsloth/NemoChonk-Nano-95B-A7B-Preview-GGUF`, in `/mnt/fast/models/mistral5-nano/`:

| File | Size | Used |
|---|---:|---|
| `UD-Q8_K_XL` (2 parts) | 54.0 GiB | yes: experts MXFP4 as released (44.6 GiB), the rest BF16 |
| `mmproj-F16.gguf` | 3.1 GiB | yes (vision) |
| `mtp-...-Q8_0.gguf` | 3.3 GiB | kept for tests, not in the preset (see MTP below) |

The UD-Q4_K_XL is 49.7 GiB: its experts are the same MXFP4, so it saves only ~4 GiB by quantising the BF16 rest. It was
not downloaded.

## Fit

The weights are larger than the two cards' 48.9 GB, so llama.cpp's `fit` (on by default) places the model: all 40
blocks and the output layer on the GPUs (`-ts 13,28`), and the expert tensors of layers 29-40 in RAM (`llama-fit-params`, 128K context). The
global `n-gpu-layers = 99` in `models-preset.ini` turns fit off ("n_gpu_layers already set by user"), and the load then
fails with out-of-memory on the 9070 XT, so the preset sets `n-gpu-layers = auto`. Loaded through the router with the
mmproj: 31.9 GB used on the R9700, 16.3 GB on the 9070 XT, ~20 GiB resident in RAM. Load time ~16 s (dio).

Context is cheap (one KV head, sparse attention): at 32K instead of 128K the cards had ~400 MiB more room, and decode
moved 34.1 -> 34.6 tok/s. A 1M preset should fit at a few percent lower speed. It was not tried.

## Speed

`throughput-test.py` (greedy, 700 tokens, prompt cache off), [`benchmarks/mistral5-nano/`](benchmarks/mistral5-nano/):

| Setup | Prompt | Prefill tok/s | Decode tok/s |
|---|---|---:|---:|
| Router preset (`-ub 2048`, mmproj) | 57 tokens | 136 | **31.5** |
| Router preset (`-ub 2048`, mmproj) | 31,798 tokens | **690** | 30.0 |
| Router, `-ub 512` (first preset) | 57 / 31,798 / 99,298 tokens | 144 / 520 / 479 | 32.7 / 31.2 / 30.1 |
| Standalone, no mmproj, `-ub 512` | 57 tokens | 168 | 34.1 |
| Standalone, no mmproj, `-ub 2048` | 31,798 tokens | 714 | 31.9 |
| Standalone, no mmproj, `-ub 4096` | 31,798 tokens | 758 | 30.1 |

- Prefill is slow for a 7B-active model because the experts held in RAM are copied to the cards for every ubatch.
  A bigger ubatch copies them less often, but its compute buffer pushes a few more experts out of VRAM. The preset uses
  2048: +33% prefill for -4% decode. A 120K prompt still takes ~3 minutes.
- The vision projector costs ~1.4 tok/s of decode (3.1 GiB of VRAM that would otherwise hold experts).

## MTP

The MTP head ships as a separate GGUF and loads as a draft model (`--model-draft mtp-...Q8_0.gguf --spec-type
draft-mtp`; llama.cpp refuses it in the trunk). Standalone, no mmproj, 128K, greedy:

| Drafted tokens (`--spec-draft-n-max`) | Accepted | Decode tok/s |
|---:|---:|---:|
| none | | 34.1 |
| 1 | 63.2% | 34.9 |
| 2 | 56.3% | 34.4 |
| 3 (default) | 41.6% | 30.2 |

For comparison, the Qwen3.8 MTP heads accept 85% on the same prompt. With experts in RAM, a verify pass reads more of
them, and the head takes ~5 GB of RAM and some VRAM. One drafted token gains 2%, so the preset does without it.
Low acceptance at greedy is unusual for a native MTP head. It may be the preview head, or llama.cpp's two-day-old
implementation. Worth rechecking when upstream moves.

## Long context

`needle.py` through the router (five planted facts, then a 400-token summary), [`needle/`](benchmarks/mistral5-nano/needle/),
at `-ub 512`:

| Prompt tokens | Prefill | Recall | Decode tok/s |
|---:|---:|---|---:|
| 8,637 | 16.3 s (529 tok/s) | 5/5 | 32.0 |
| 66,111 | 131.6 s (503 tok/s) | 5/5 | 30.5 |
| 120,836 | 255.5 s (473 tok/s) | 5/5 | 29.9 |

## Thinking, vision, tools

- `thinking-check.py` 7/7: the router's per-request thinking patch maps `minimal` to `low`, `none` / no field turns
  thinking off, Anthropic `enabled` / `adaptive` turn it on.
- Vision ([`vision-tools.py`](benchmarks/mistral5-nano/vision-tools.py), effort `low`): on `vision-probe.png` it read
  `PROBE-770487`, the red circle, blue square and green triangle, and answered 7 + 35 = 42 (19 s).
- Tools: asked for the weather in two cities, it made two `get_weather` calls in one turn with correct arguments
  (3.0 s), then answered from both results (2.2 s).

## Preset

Removed on 2026-12-19 with its files, in favour of the Radiance preset ([mistral5-nano-radiance.md](mistral5-nano-radiance.md)),
which holds the short names; the settings are in git history. It was `mistral5-nano-q8-128k` in
[models-preset.ini](models-preset.ini): UD-Q8_K_XL + mmproj, `n-gpu-layers = auto`, 128K, `-ub 2048 -b 2048`,
flash attention, the model card's sampling, `reasoning-budget = 1024` like the other llama.cpp presets.
