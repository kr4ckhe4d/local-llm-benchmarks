# Muse Glimmer 1.5 and Nemotron Cascade 3 on llama.cpp (2026-12-19)

Two 30B models for local coding agents came out on 2026-12-18. The user asked to test both ("test muse glimmer 1.5 and
cascade 3"). Both run on the router's llama.cpp build (fork `router` branch, upstream e922afc6e) as 256K presets, like
every other preset since that morning ([radiance-256k.md](radiance-256k.md)). This page covers speed, long-context
recall, the thinking switch, tool calls and vision. Answer quality (agent and code tests) is not measured yet.

Both presets were removed on 2026-12-20. Cascade 3 moved to Radiance ([cascade3-radiance.md](cascade3-radiance.md)),
and the stock Glimmer preset and Meta's GGUFs were deleted (user: "delete muse-glimmer-1.5-30B-int4-256k"). The
uncensored Glimmer runs on Radiance ([glimmer-uncensored-radiance.md](glimmer-uncensored-radiance.md)).

| | Muse Glimmer 1.5 | Nemotron Cascade 3 |
|---|---|---|
| Release | meta-models/Muse-Glimmer-1.5-30B, Apache 2.0 | nvidia/Nemotron-Labs-Cascade-3-30B-A3B, OpenMDW 1.1 |
| Architecture | dense 30B, 52 layers: 39 sliding-window (2,048) + 13 global, 2 KV heads | Nemotron-H: Mamba-2 + 6 attention layers, MoE 128 experts top 6 + 1 shared, 3B active |
| Inputs | text, image, video | text |
| Thinking | effort low / medium / high / xhigh, no off level | on / off (`enable_thinking`) |
| File here | Meta's own GGUF of its INT4 quantization-aware model (Q4_K, 15.7 GB) + DFlash-2 drafter (1.9 GB) + INT4 mmproj | Q8_0 converted here from the BF16 release (33.6 GB) |
| Router preset | `muse-glimmer-1.5-30B-int4-256k` (removed 2026-12-20 with its files) | `nemotron-cascade-3-30B-A3B-q8-256k` (removed 2026-12-20 for the Radiance preset) |
| Cards | R9700 alone (22.5 GB at 256K) | both, split by layers |
| Decode, short prompt (router) | **85.3 tok/s** (DFlash-2, 15 drafted, 21% accepted) | **97.6 tok/s** |
| Recall, five facts | 5/5 at 6K, 32K, 248K | 5/5 at 33K, 243K |
| Prefill at ~32K / ~245K | 1,206 / 749 tok/s (26 s / 5.5 min) | 4,855 / 2,774 tok/s (7 s / 88 s) |
| Decode at ~245K (summary) | 32.6 tok/s | 79.7 tok/s |
| Tool calls | 2 parallel calls, then a correct answer | 2 parallel calls, then a correct answer |
| Vision | code, three shapes and the sum read correctly | (no vision) |

For comparison, the default Qwen4-35B-A3B IQ6R on Radiance decodes ~459 tok/s through the router and prefills
~10,600 tok/s at 246K.

## Muse Glimmer 1.5: card layout and the drafter

llama-bench without a drafter (fa on, pp2048 / tg128):

| Layout | Prefill | Decode |
|---|---:|---:|
| R9700 alone | 1,437 | 35.4 |
| both cards, split by layers | 1,911 | 33.7 |
| both cards, tensor split 1:2 | 1,646 | 43.4 |
| both cards, tensor split even | 2,022 | 53.8 |

The tensor split is fastest without a drafter, but Meta's DFlash-2 drafter asserts with it
(`ggml-backend-meta.cpp:587`, `GGML_ASSERT(src_ss[0].axis != GGML_BACKEND_SPLIT_AXIS_0)`, right after "DFlash target
features via device buffer"). Through the router (`throughput-test.py`, 700 tokens, 2 runs):

| Setup | Decode | Drafts accepted |
|---|---:|---:|
| tensor split, no drafter | 53.0 | |
| layer split, DFlash-2, 3 drafted (default) | 48.5 | 58.8% |
| R9700 alone, DFlash-2, 3 drafted | 50.2 | 58.8% |
| R9700 alone, 6 / 8 / 10 / 12 drafted | 80.0 / 79.4 / 82.7 / 81.4 | 43 / 34 / 29 / 24% |
| layer split, 6 / 10 drafted | 75.7 / 78.9 | 43 / 29% |
| **R9700 alone, 15 drafted (preset)** | **85.0** | 21% |

The drafter works in blocks of 16; longer drafts keep paying even as the accepted share falls. The preset runs on the
R9700 only, so it prefills at one card's rate (~1.2K tok/s): a 248K prompt takes 5.5 minutes.

Thinking: the template knows only low / medium / high / xhigh and defaults to xhigh. The preset sets
`chat-template-kwargs = {"reasoning_effort":"low"}`, so a request naming no effort gets low. A request asking for
`none` (or Anthropic thinking off) still gets xhigh: the router's per-request thinking patch turns thinking off and drops
the effort level, and the template falls back to its default. The preset's 1,024-token thinking budget caps it.
`thinking-check.py` shows those three rows as wrong by design ([thinking-check.txt](benchmarks/glimmer-1.5/thinking-check.txt)).

The first tests ran on a router build without two later upstream mtmd fixes for Glimmer (video frame sampling, BF16
accumulation in the vision graph). The image test passed without them, and again on the router rebased onto upstream
`8f3abefc7` the same evening, which has both (85.1 tok/s, Cascade 3 97.5).

## Nemotron Cascade 3

No GGUF from a known publisher existed, so the BF16 release (63 GB) was converted with `convert_hf_to_gguf.py
--outtype q8_0`. The converter printed a NumPy "invalid value encountered in cast" warning; a scan found no NaN or inf
in any of the 6,243 source tensors or in the dequantized GGUF. llama.cpp has no tensor split for `nemotron_h_moe`, so
it splits by layers: llama-bench 104.9 tok/s decode, 5,198 prefill (pp2048).

Thinking: the template thinks unless told not to. `none`, Anthropic thinking off and the effort levels all work
(`thinking-check.py` 6/7). A request with no field thinks: the router runs in its default mode, not `nothink`, so
Bonsai does the same there. Setting
`chat-template-kwargs = {"enable_thinking":false}` on the preset fixed that row but beat requests that ask for
thinking (4 of 7 wrong), so it is not set.

## Test harness changes

`benchmarks/radiance-long/needle.py` gained `--effort` (default `none`; Glimmer needs `low`, since its `none` means
xhigh) and now grades the answer text alone when the server separates it from the thinking: Glimmer's thinking quoted
the question's letter lines and hid the answer from the grader (first runs read 0/5 and 4/5).

Results: [benchmarks/glimmer-1.5/](benchmarks/glimmer-1.5/), [benchmarks/cascade-3/](benchmarks/cascade-3/).

## Not done

- Answer quality: neither model has been through the agent or code-quality tests.
- Radiance: it has `museglimmer` and `nemotronh` architectures, and both could be converted from BF16 (Glimmer's BF16
  is not downloaded). AtomicChat's uncensored Glimmer was converted from its Q8_0 GGUF on 2026-12-20:
  [glimmer-uncensored-radiance.md](glimmer-uncensored-radiance.md) (W4A8 ~104 tok/s on the R9700, but more drift).
  Cascade 3 turned out not to fit `nemotronh` (plain MoE, 1,856-wide experts); a port on the fork serves it
  (2026-12-20): [cascade3-radiance.md](cascade3-radiance.md), IQ4R-V4 172 tok/s on both cards, KLD 0.045 against the
  Q8_0. That Radiance preset replaced the llama.cpp one the same day: the Q8_0 preset and file are removed, and its
  name is an alias of the Radiance preset.
- Glimmer Q8_0 against Meta's INT4 (KLD against BF16): skipped at the user's request for now.
- Client lists (pi picks the presets up from the router; Qwen Code and DSH templates do not list them yet).
