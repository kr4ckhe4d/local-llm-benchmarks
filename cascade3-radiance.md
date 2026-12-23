# Nemotron Cascade 3 on Radiance: a plugin port (2026-12-20)

The user asked to "see if we can run cascade3 on radiance" and then said yes to porting it on the fork. No Radiance
release serves nvidia/Nemotron-Labs-Cascade-3-30B-A3B (2.9.0, 2.10.1 and 2.11.0 all refuse it), and no upstream issue
or PR covers it. Radiance's `nemotronh` plugin was written for Nemotron-3.5-Bolt-74B. This page covers extending it to
Cascade 3, three builds converted from the BF16 release, their drift against the llama.cpp Q8_0, and speed against
llama.cpp on the same two cards.

**Result.** The calibrated 4-bit Radiance build (IQ4R-V4, 18.6 GB) on both cards decodes 172 tok/s and prefills
~13,900 tok/s. The router's llama.cpp Q8_0 does 105 and ~4,900; llama.cpp's own Q4_K_M at best 140 and ~5,200.
Radiance's build also drifts half as much as that Q4_K_M: chat KLD 0.045 against 0.095, both measured against the Q8_0.
It runs from an out-of-tree plugin build, not a full image rebuild. A calibrated 6-bit build (IQ6R, 26.2 GB) drifts a
third less again (KLD 0.029) at 165 tok/s, and it is what the router serves: the preset
`nemotron-cascade-3-30B-A3B-radiance-iq6r-256k` (user: "Switch to 6-bit"), the router's only Cascade 3 preset. The
llama.cpp Q8_0 preset and both GGUFs were removed (user: "Radiance only"); the old preset names, including the IQ4R-V4
preset's, are aliases of this one.

**As a coding agent it trails Qwen4** (2026-12-23): 20 of 24 runs on agent-eval's 8 hardest tasks with thinking on, against
24 of 24, at five times the time per run ([below](#coding-with-thinking-on-2026-12-23)).

## What Cascade 3 needs that Bolt does not

| | Nemotron-3.5-Bolt-74B (what the plugin served) | Nemotron Cascade 3 30B-A3B |
|---|---|---|
| Config | `nemotron_h_omni` / Puzzle, `layers_block_type` list | plain `nemotron_h`, `hybrid_override_pattern` string (`M`, `E`, `*`) |
| Tensor names | under `language_model.` | no prefix (`backbone.*`, `lm_head`) |
| MoE | latent: fc1 down to a latent, experts there, fc2 back | plain: experts on the 2,688-wide hidden state |
| Routed expert width | whole 128-column blocks | 1,856 = 14.5 x 128 |
| Mamba gated-norm group | 1,024 (fixed in the plugin) | 4,096 / 8 groups = 512 |
| `scoring_func` | `sigmoid` stated | absent (HF's NemotronH router is sigmoid) |

Layout: 52 blocks (23 Mamba-2, 23 MoE, 6 NoPE attention), 128 routed experts top 6 + 1 shared (3,712 wide), relu²,
routed scale 2.5, 32 query / 2 KV heads, no MTP, no vision.

## The port

Branch `cascade3-nemotronh` of `~/code/radiance` (from v2.11.0; commit 5d1e9fa9, pushed to the GitHub fork). The diff is
[benchmarks/cascade3-radiance/nemotronh-cascade3.patch](benchmarks/cascade3-radiance/nemotronh-cascade3.patch):
`arch/nemotronh/nemotronh.cpp` +125/-43 and `arch/common/rad_block_moe_q.h` +10.

- **Block kinds** from `hybrid_override_pattern` when there is no `layers_block_type`; the layer count from it when
  the config has none.
- **Checkpoint prefix**: `language_model.` unless `model_type` is `nemotron_h`.
- **Plain MoE**: with no `moe_latent_size`, the "latent" plane is the hidden state itself. A copy of the normed input
  goes to MoeQ, because MoeQ's gather writes the routed sum over its input plane and the shared expert still reads the
  original. The routed sum and the shared expert are added in one op, then one all-reduce, as before.
- **Expert padding**: 1,856 is not whole 128-column blocks, so the plugin zero-pads each expert to 1,920 at
  conversion (`map_pad`): up_proj gains 64 zero rows, down_proj 64 zero columns. relu²(0) = 0, so this is exact.
  MoeQ got a `pad_ff` field for it. GPT-OSS does the same kind of padding with a separate script
  (`tools/gptoss_prep.py`).
- **Two-rank expert split**: 15 blocks do not halve, so at tp 2 each expert is cut 8 + 7 blocks, with the wider half
  alternating by expert parity (MoeQ's existing `ff_lo`/`ff_hi`; the plugin only had the four-rank form).
- **Mamba norm group** = inner width / `n_groups` instead of the constant 1,024.
- **`scoring_func`** defaults to sigmoid when absent.

**Running it without rebuilding the image.** A Radiance image build would pull ROCm again and rebuild its LLVM stage
(both deleted in the 2026-12-20 Docker cleanup). Instead, [build-plugin.sh](benchmarks/cascade3-radiance/build-plugin.sh)
builds only `nemotronh.so`. It compiles against the headers and cmake package inside `stilldeadcode/radiance:2.11.0`,
in an `ubuntu:24.04` container, so the plugin links the image's own libstdc++. The build takes about a minute.
Mounting that directory first on `RADIANCE_HOME` makes the engine load it instead of the image's copy ("is shadowed
by /plugins/architectures/nemotronh.so"), in `rad-convert` and in the server alike.

## Builds

All from the BF16 release (59 GB), converted with Radiance 2.11.0 + the plugin. Recipes are in
[benchmarks/cascade3-radiance/](benchmarks/cascade3-radiance/).

| Build | Experts | Rest | Size | Converted in |
|---|---|---|---|---|
| IQ8R | rotated int8, a scale a 128 (RTN) | rotated int8 a 128 | 33.8 GB | 13 min, CPU |
| W4I8 | rotated int4 a 128 (RTN, data-free) | as IQ8R | 18.6 GB | 12 min, CPU |
| IQ4R-V4 | up: 4-bit trellis (tcq 16, mad); down: 4-bit codebook at E4M3 scales a 64; GPTQ, calibrated | as IQ8R | 18.6 GB | 25 min, both GPUs |
| IQ6R | up and down: 6-bit trellis (tcq 16, mad, gain 1.24) as Radiance's Qwen4 IQ6R; GPTQ, calibrated | as IQ8R | 26.2 GB | ~30 min, both GPUs |

In every build the head stays bf16, because this plugin serves the head only as bf16 or llama.cpp blocks.
Mamba's dt rows, the norms, the embedding and the conv taps are also left as stored.

**Calibration.** The nemotronh plugin records calibration through the older environment protocol
(`RADIANCE_CALIB_DIR`, `RADIANCE_CALIB_LAYERS` as `lo-hi`, `RADIANCE_CALIB_TOKENS`), not the yaml's `calib-dir`. The
first run therefore wrote nothing. It also refuses to record through rotated int8-activation experts, so calibration
ran on a separate build with plain (unrotated) int4 experts. That build was deleted afterwards.

The corpus was 303 no_robots chats rendered with Cascade's template, 90,812 tokens
([calib.sh](benchmarks/cascade3-radiance/calib.sh)). It ran in two halves of the layers on the R9700, 7 to 8 minutes
each. Output: 2,990 Gram files, 42 GB. Each layer has a pooled Gram for each expert input plus one per expert for the
down projection. Most experts were routed fewer than 7,680 rows (4x their width), so GPTQ used the layer's pooled down
Hessian for them. A corpus about three times larger would give most experts their own.

IQ6R (added the same afternoon, user: "Try 6-bit") was calibrated the same way, with the same corpus, on a fresh
int4 calibration build; the Grams and that build were deleted after. Script: [chain3.sh](benchmarks/cascade3-radiance/chain3.sh).

## Quality: drift against the llama.cpp Q8_0

[chat-kld.py](benchmarks/chat-kld.py) setup: 32 prompts, thinking off, top-20. The reference answers come from the
router's Q8_0 (converted from BF16 on 2026-12-19). Results:
[benchmarks/chat-kld/results.txt](benchmarks/chat-kld/results.txt).

| Build | Mean KLD | Median | 99th pct | Same top token |
|---|---|---|---|---|
| Radiance IQ8R (tp 2, experts tiered to host RAM) | 0.022 | 0.0002 | 0.36 | 96.3% |
| Radiance IQ6R, tp 2 | **0.029** | 0.0003 | 0.43 | **95.9%** |
| Radiance IQ6R, R9700 alone | 0.030 | 0.0003 | 0.47 | 95.8% |
| Radiance IQ4R-V4, tp 2 | 0.045 | 0.0005 | 0.63 | 94.6% |
| Radiance IQ4R-V4, R9700 alone | 0.046 | 0.0005 | 0.66 | 94.3% |
| Radiance W4I8 (uncalibrated) | 0.079 | 0.0010 | 1.10 | 92.9% |
| llama.cpp Q4_K_M (from a BF16 GGUF, no imatrix, 24.5 GB) | 0.095 | 0.0014 | 1.43 | 91.7% |

How to read these:

- **The port is correct.** The first answer was "The capital of France is Paris.", and the median KLD of IQ8R is
  0.0002. Its mean of 0.022 comes from a tail of positions, and Qwen4's IQ8R (another hybrid recurrent model) shows
  the same against its BF16: 0.027. Dense models score ~0.001 (Glimmer IQ8R 0.0013).
- **The two-rank split is right.** IQ4R-V4 at tp 2 (8 + 7 blocks an expert) and at tp 1 agree within noise.
- **Calibration nearly halves the 4-bit drift**: 0.079 uncalibrated, 0.045 calibrated.
- **6-bit experts cut the drift by a third** (0.045 to 0.029), most of the way to IQ8R's 0.022, and the same top
  token rises from 94.6% to 95.9%.
- **The fair 4-bit comparison favours Radiance**: Radiance's calibrated 4-bit drifts half as much as llama.cpp's
  Q4_K_M, at three quarters of its size. llama.cpp's Q4_K_M had no imatrix; an imatrix would narrow the gap.

## Speed

[compare.sh](benchmarks/cascade3-radiance/compare.sh) setup: 128K context, greedy, thinking off, bf16 KV,
`engine-bench.py` from the client, router stopped. Results are in
[run-speed/](benchmarks/cascade3-radiance/run-speed/). Units are tok/s; prompt sizes are ~2K, 8K, 31K and 62K tokens.

| Setup | Decode | Prefill 2K / 8K / 31K / 62K | Decode at 8K / 31K / 62K | 4 streams |
|---|---|---|---|---|
| llama.cpp Q8_0, both cards by layers (router) | 104.9 | 4,044 / 4,885 / 4,854 / 4,412 | 103.1 / 100.3 / 97.4 | 224 |
| llama.cpp Q4_K_M, both cards by layers | 124.6 | 4,108 / 5,240 / 5,116 / 4,628 | 121.6 / 117.8 / 113.7 | 266 |
| llama.cpp Q4_K_M, R9700 alone | 139.6 | 3,611 / 3,712 / 3,414 / 3,072 | 136.7 / 131.9 / 126.9 | 282 |
| Radiance IQ4R-V4, R9700 alone | 124.3 | 10,241 / 9,967 / 8,944 / 7,653 | 122.8 / 119.2 / 115.5 | 326 |
| **Radiance IQ4R-V4, both cards (tp 2)** | **172.3** | **13,940 / 13,859 / 13,003 / 11,673** | **171.0 / 165.1 / 161.2** | **497** |
| Radiance IQ6R, R9700 alone | 118.6 | 10,464 / 9,991 / 9,031 / 7,861 | 117.2 / 114.0 / 110.1 | 286 |
| Radiance IQ6R, both cards (tp 2) | 164.8 | 13,589 / 14,150 / 13,221 / 11,767 | 163.1 / 158.1 / 154.3 | 443 |
| Radiance W4I8, both cards | 178.7 | 14,084 / 14,201 / 13,085 / 11,708 | 177.1 / 171.6 / 166.6 | 500 |

- **Against the router's Q8_0**, Radiance IQ4R-V4 on both cards decodes 1.64x as fast, prefills 2.6 to 3.4x as
  fast, and serves 4 streams at 2.2x the aggregate. Some of that comes from 4-bit weights (KLD 0.045 against the Q8_0).
- **Against llama.cpp at 4 bits**, its fastest layout being the R9700 alone, Radiance is 1.23x the decode and
  3.7x the prefill at 8K, and 1.8x with 4 streams. It does this with half the drift.
- **W4I8** is 4% faster than IQ4R-V4, because rounding to int4 is a cheaper kernel than the trellis decode. It drifts
  75% more, so IQ4R-V4 is the build to use.
- **IQ6R against IQ4R-V4**, both cards, timed back to back in [run-speed-iq6r/](benchmarks/cascade3-radiance/run-speed-iq6r/)
  (IQ4R-V4 172.4 decode, 14,062 prefill at 8K, 498 with 4 streams, as before): decode 4% slower (164.8), prefill the
  same, 4 streams 11% lower (443). Its weights stay in VRAM, 11.7 GiB a card against 8.3, leaving a 1.6 GiB KV cache
  a card at 128K (VRAM 14.3 / 14.9 GB used).
- **IQ8R** does not fit the two cards: about 32 GB of weights, so the 16 GB RX 9070 cannot hold its half. It ran only
  with experts tiered to host RAM, for the KLD check, and was not timed.
- At tp 2 the IQ4R-V4 used 10.8 GB and 11.3 GB of the two cards at a 128K window with 4 sequences, so a 256K preset
  fits.

## On the router

User: "Add router preset". The router's Radiance shim starts a release image unless the yaml names a `router-image`.
The image here is `radiance:cascade3-nemotronh`: the 2.11.0 release plus the plugin file, built in seconds by a
two-line Dockerfile ([Dockerfile.router](benchmarks/cascade3-radiance/Dockerfile.router)). The yaml is
[radiance/cascade3-iq6r.yaml](radiance/cascade3-iq6r.yaml) (until the 6-bit switch, `cascade3-iq4r.yaml` with the IQ4R-V4
build), and the preset answers to `cascade-3`, `nemotron-cascade-3`, `cascade-3-30B-A3B`
and the removed llama.cpp preset's name `nemotron-cascade-3-30B-A3B-q8-256k`, as well as `cascade-3-radiance` and
`nemotron-cascade-3-radiance`. The comparison table's right column was measured before the llama.cpp preset was
removed.

| Through the router | Radiance IQ6R (served) | Radiance IQ4R-V4 (first preset) | llama.cpp Q8_0 preset (2026-12-19) |
|---|---|---|---|
| Load | | under 5 s | |
| Decode, short prompt | 165.0 tok/s | 172.3 tok/s | 97.6 tok/s |
| Recall, five facts at ~244K tokens | 5/5 | 5/5 | 5/5 |
| Prefill at ~244K | 7,316 tok/s (33 s) | 7,233 tok/s (34 s) | 2,774 tok/s (88 s) |
| Decode at ~244K (400-token summary) | 135.5 tok/s | 139.9 tok/s | 79.7 tok/s |
| Thinking switch (`thinking-check.py`) | 7/7 | 7/7 | 6/7 |
| Tool calls | 2 parallel calls, then a correct answer | the same | the same |

- **Memory**: IQ6R holds 11.96 GiB of weights a card plus a 1.77 GiB KV cache, enough for 2.2 full 256K sessions
  (IQ4R-V4: 8.26 + 3.09 GiB, four sessions). Cascade has only six attention layers, 3 KiB a token. VRAM in use: 14.9
  and 15.4 GB. 10.6 GiB of host RAM is locked.
- **Thinking**: the template thinks unless told not to. With nothing set, 3 of 7 rows were wrong. A request naming no
  setting thought, and so did Anthropic's thinking=None. `minimal` turned thinking off. The yaml now sets
  `chat-template-kwargs: {enable_thinking: false}` as the default and maps `minimal` to `low`. Requests that ask for
  thinking still get it, unlike the same default on the llama.cpp preset.

Results: IQ6R in [benchmarks/cascade3-radiance/router-iq6r/](benchmarks/cascade3-radiance/router-iq6r/) (thinking, tools)
and [benchmarks/radiance-256k/run-cascade3-iq6r/](benchmarks/radiance-256k/run-cascade3-iq6r/) (needle, router decode);
IQ4R-V4 in [router/](benchmarks/cascade3-radiance/router/) and [run-cascade3/](benchmarks/radiance-256k/run-cascade3/).

## Coding with thinking on, 2026-12-23

The user asked to test Cascade 3 next to Qwen4 and DeepSeek V4.1 1214: agent-eval's 8 hardest tasks, three times each, the router
preset unchanged, thinking on, up to 32,768 tokens a reply.

| | runs pass | time / run | tokens / run | runs that used every turn |
|---|---:|---:|---:|---:|
| Qwen4-35B-A3B IQ6R | 24/24 | 1.3 min | 16.0K | 7 |
| DeepSeek V4.1 1214, 1.83 bpw | 22/24 | 11.9 min | 27.2K | 3 |
| **Cascade 3 IQ6R** | **20/24** | **6.2 min** | **52.3K** | **21** |

- **The score gap to Qwen4 is not proven** (Fisher p = 0.11). The time gap is large.
- **It spends its turns investigating.** The first change to the source comes at turn 36 of 50 (median), against turn 9 for Qwen4.
  All 4 failures ran out of turns or reply tokens before a working fix was in.
- **The setup held up**: 1 malformed tool call in 24 runs, no false claims, no repetition loops.
- **Not tried**: thinking off, the other 13 tasks, or more turns per task.

Per task, and what each failure did: [agent-eval.md](agent-eval.md). Run log:
[run-cascade3-think.log](benchmarks/agent-eval/run-cascade3-think.log).

## Files

- Radiance builds in `/mnt/fast/radiance-models/cascade-3/`: `cascade3-iq6r.rad` (served). Published 2026-12-20 (user: "Push huggingface") as
  [kr4ckhe4d/Nemotron-Labs-Cascade-3-30B-A3B-Radiance-IQ6R](https://huggingface.co/kr4ckhe4d/Nemotron-Labs-Cascade-3-30B-A3B-Radiance-IQ6R)
  with the plugin `.so` for the 2.11.0 image, its Dockerfile, the recipe, a sample config and the OpenMDW 1.1 license. IQ4R-V4 (deleted after the
  switch), IQ8R, W4I8 and the calibration Grams were deleted for space; their recipes are kept. IQ8R and W4I8 rebuild
  in ~13 minutes each, the calibrated builds in about an hour with the Grams ([chain3.sh](benchmarks/cascade3-radiance/chain3.sh)).
- The plugin build is `/mnt/fast/cascade3-build/home/architectures/nemotronh.so`, and the router image is
  `radiance:cascade3-nemotronh`. The BF16 source was moved on 2026-12-20 to barracuda,
  `llm-models/sources/Nemotron-Labs-Cascade-3-30B-A3B/` (SHA256SUMS checked there; the weights match Hugging Face's
  hashes). For the 6-bit build it was downloaded again from Hugging Face to `/mnt/fast/hf-src/cascade-3` (checked
against the same sums): copying back from barracuda ran at 4 MB/s, because this PC's 10G port logs receive errors.
- llama.cpp GGUFs (the Q8_0 and the Q4_K_M) were deleted on 2026-12-20. Both were made here, so they can be rebuilt
  from the BF16 source in a few minutes.

## Not done

- Client lists: the Qwen Code and DSH templates do not list the preset (pi picks it up from the router).
- Answer quality: only agent-eval's 8 hardest tasks with thinking on ([above](#coding-with-thinking-on-2026-12-23)). Not the full
  21 tasks, thinking off, or the code-quality test.
- An int8 head: the plugin serves the head as bf16 only (0.7 GB). An int8 head helped Glimmer's decode by ~7%.
- A larger calibration corpus (~300K tokens) so most experts get their own down-projection Hessian.
- Upstreaming: the branch is on the GitHub fork, [kr4ckhe4d/radiance cascade3-nemotronh](https://github.com/kr4ckhe4d/radiance/tree/cascade3-nemotronh)
  (commit 5d1e9fa9 on 2.11.0, pushed 2026-12-20); Radiance itself takes changes on Codeberg.
