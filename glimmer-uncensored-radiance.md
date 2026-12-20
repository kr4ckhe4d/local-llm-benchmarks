# Muse Glimmer 1.5 Uncensored on Radiance (2026-12-20)

The user asked to download AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF, convert it to Radiance, run it there and
look for any speed gain over llama.cpp, then move the model to barracuda. The model is Meta's Muse Glimmer 1.5 30B
([glimmer-cascade-3.md](glimmer-cascade-3.md)) with a rank-1 refusal-direction edit baked into every GGUF (AtomicChat's
card: no refusals on its held-out prompts, MMLU unchanged).

**Result:** Radiance is both faster and better than AtomicChat's own 4-bit GGUF, with the calibrated build. Radiance's
IQ4R-V4 recipe (GPTQ trellis codes, the MLP calibrated on 42,914 chat tokens captured with Radiance itself), with an int8
lm_head, on **both cards** with the vision tower in host RAM and Meta's DFlash2 drafter on the adaptive window, decodes
**152 tok/s** against **77.7** for AtomicChat's Q4_K_M on llama.cpp (2.0x; the router's stock Glimmer 1.5, Meta's INT4
+ DFlash-2, does ~85), prefills **~4K tok/s** against ~1.1K, and holds **99 tok/s at 58K tokens** against 40. Its drift
from the Q8_0 is below the Q4_K_M's: chat KLD **0.025** against 0.036, 94.5% against 93.8% same top token. Images still
work (vision probe 5/5 in 1.0 s).

**On the router** since 2026-12-20 as `muse-glimmer-1.5-uncensored-radiance-iq4r-256k` (aliases glimmer-uncensored,
glimmer-1.5-uncensored, muse-glimmer-1.5-uncensored; [radiance/glimmer-uncensored-iq4r.yaml](radiance/glimmer-uncensored-iq4r.yaml)):
both cards, vision tower in RAM, adaptive window, 256K, prefix cache 8 GiB, Meta's sampling (temp 1.0, top-p 0.95,
top-k 64). Through the router: 140.7 tok/s decode (engine-bench, effort low), and 5/5 facts recalled from a
244,757-token prompt (prefill 2,537 tok/s, then 76 tok/s decode). Recall needs `needle.py --recall-tokens 4096`: with
the default 200 the reasoning found all five and the answer stopped at "D:" (3/5). No effort, `none` and `minimal` all
get low (`reasoning-effort-map`), checked: 46-47 tokens for a one-line sum against 165 at high. The KV cache is 3.80 GiB
a card, 565,920 tokens: 2.2 full-length sessions at 256K.

The first 4-bit build, Radiance's data-free W4A8 recipe, was fast on one card (~104 tok/s) but drifted 3x as far as
the Q4_K_M (KLD 0.111); the 8-bit IQ8R matched the Q8_0 (KLD 0.0013) but does not fit these two cards with its drafter.

## Files and conversion

| | |
|---|---|
| Downloaded | `Muse-Glimmer-1.5-30B-Uncensored-Q8_0.gguf` (29.6 GB), `-Q4_K_M.gguf` (16.9 GB), `mmproj-...-BF16.gguf`, the LoRA, all matching AtomicChat's SHA256SUMS |
| Source for Radiance | the Q8_0, dequantized to an HF BF16 checkpoint ([gguf2hf.py](benchmarks/glimmer-uncensored-radiance/gguf2hf.py)) |
| Vision tower | Meta's BF16 (`model-00012-of-00012.safetensors` of meta-models/Muse-Glimmer-1.5-30B); AtomicChat ships it unchanged |
| Drafter | meta-models/Muse-Glimmer-1.5-30B-assistant (DFlash2, BF16, sha256 checked) |
| Engine | Radiance 2.9.0 (`stilldeadcode/radiance:2.9.0`, the router's image) |

Radiance's `rad-convert` reads GGUF, but its GGUF reader has no `muse-glimmer` mapping, so the Q8_0 went through an HF
checkpoint first. `gguf2hf.py` undoes llama.cpp's conversion (`conversion/muse_glimmer.py`): it subtracts the +1 from the
four per-layer norms, permutes q/k back to rotate_half order and drops the q/k norms that carry `qk_scale_factor`. Checked
against Meta's BF16 tensors in shard 12: norms exact, unedited weights within Q8_0 rounding (0.55% RMS), the edited
o_proj/down_proj 1.5%.

Two changes were needed on top of Radiance's stock `museglimmer-30b-*` recipes:

- The DFlash2 drafter must be block FP8, MXFP4 or rotated int8 (`rad_block_dflash2.h`); a BF16 drafter is refused at
  declare time. The drafter lines of Radiance's `nanbeige4.3-33b-iq8r-df2` recipe (rotated int8) were added.
- Radiance 2.9.0 cannot compile Meta's 1.5 chat template (`is sameas false`), so `/v1/chat/completions` answers 501.
  [muse15-radiance.jinja](benchmarks/glimmer-uncensored-radiance/muse15-radiance.jinja) is Meta's template with only those
  two lines rewritten as `is sameas(false)`, set with `override-chat-template`. (A template published with another 1.5
  Radiance build also changes the tool-call rules; not used.)

| Build | Size | Contents |
|---|---:|---|
| W4A8 (`museglimmer-30b-w4a8` recipe; deleted) | 25.6 GB | int4 trunk (int8 v_proj), bf16 embedding, head and vision, int8 drafter; RTN with a scale search, no calibration |
| int8-head sidecar (`rad-sidecar`, [head-i8.recipe](benchmarks/glimmer-uncensored-radiance/head-i8.recipe)) | 1.4 GB | the 202K x 6656 lm_head as int8 (bf16 scale per 128), loaded with `weight-sidecar` |
| IQ8R (`museglimmer-30b-iq8r` recipe) | 36.5 GB | rotated int8 trunk and head, bf16 embedding and vision, int8 drafter |
| **IQ4R-V4** (`museglimmer-30b-iq4r-v4` recipe, unchanged) | 26.2 GB | 4-bit trellis codes (5-bit o_proj) after a 128-wide Hadamard, GPTQ; MLP against the captured Grams, attention and drafter without (the recipe's nearest-round fallback); bf16 embedding, head and vision |
| IQ4R-V4 int8-head sidecar | 1.4 GB | the same head-i8.recipe, written from the IQ4R-V4 container (a sidecar serves only the container it was read from) |

W4A8 and IQ8R took ~17-20 minutes each on the CPU. IQ4R-V4 took 59 minutes with GPTQ on both GPUs (`--gpus 0,1`).

### Calibration for IQ4R-V4

The recipe reads MLP Hessians (RADGRAM2 files). Radiance records them itself: `calib-corpus` / `calib-dir` /
`calib-layers` in the model's yaml replace the server with one prefill pass over a JSONL corpus, and Glimmer's plugin
records the BF16-domain Gram of each linear's input ([calib.sh](benchmarks/glimmer-uncensored-radiance/calib.sh)).

- Corpus: 107 chats from HuggingFaceH4/no_robots (train_sft, seed 1), prompt and human-written answer rendered with
  Meta's template, 42,914 tokens ([make-calib-corpus.py](benchmarks/glimmer-uncensored-radiance/make-calib-corpus.py)).
  Kept apart from the KLD prompts.
- Recorded on the W4A8 + int8-head build (R9700, no drafter), so the Grams carry that build's own drift; the BF16
  checkpoint does not fit the cards. Two runs of 26 layers (~1 GB of host accumulators a layer), ~4.5 minutes each.
- [tools/calib_st2gram.py](benchmarks/glimmer-uncensored-radiance/tools/calib_st2gram.py) (Radiance's script) turns the
  safetensors into RADGRAM2 files named after the checkpoint linears; rad-convert looks them up by its own names
  (`gram.r0.blk.N.ffn_gate_up.bin`, `gram.r0.blk.N.ffn_down.bin`), so those are hard links to the gate_proj and down_proj
  files. Without them it rounds to nearest and says so per tensor.
- Disk: the BF16 checkpoint and Grams (~150 GB at the peak) went on the NVMe. `/` is a Crucial BX500 (QLC, no DRAM):
  writing the first 25 GB of Grams there pushed IO pressure to 97% and writes to ~1 MB/s for minutes, stalling docker
  and every shell. Both were deleted after the build.

## Speed

[engine-bench.py](benchmarks/radiance-q6/engine-bench.py), timed from the client, greedy, `reasoning_effort` low (Glimmer
has no off level), 128K context, bf16 KV unless noted, machine otherwise idle. Decode = 4 prompts x 2 runs x 512 tokens.
Depth = 256 tokens after a wikitext prompt of that length.

| Setup | Decode | Prefill 2K / 30K / 59K | Decode at 30K / 59K | 4 streams |
|---|---:|---:|---:|---:|
| llama.cpp Q8_0, DFlash-2 (15), both cards by layers | 59.3 | 1,649 / 1,712 / 1,581 | 39.6 / 33.2 | 94.5 |
| llama.cpp Q8_0, tensor split, no drafter | 33.9 | 1,962 / 1,989 / 1,882 | 33.3 / 32.9 | 110.6 |
| llama.cpp Q4_K_M, DFlash-2 (15), R9700 (router preset's layout) | 77.7 | 1,159 / 1,099 / 1,024 | 50.0 / 40.1 | 117.1 |
| Radiance W4A8, R9700, no drafter | 32.4 | 2,848 / 2,702 / 2,462 | 31.3 / 30.7 | 118.0 |
| Radiance W4A8, R9700, DFlash2 | 84.4 | 2,853 / 2,656 / 2,421 | 39.5 / 21.9 | 155.3 |
| Radiance W4A8 + int8 head, DFlash2 | 104.0 | 3,006 / 2,678 / 2,451 | 44.1 / 23.4 | 201.4 |
| **Radiance W4A8 + int8 head, DFlash2, adaptive window** | **102.8** | 2,966 / 2,674 / 2,426 | 63.1 / **58.7** | 219.1 |
| the same, int8 KV | 104.7 | 2,882 / 2,652 / 2,435 | 67.5 / 60.0 | 225.1 |
| Radiance IQ8R, both cards, no drafter, vision tower in RAM, 16K | 37.6 | 4,274 (2K), 4,377 (7.5K) | | |
| Radiance IQ4R-V4, R9700, DFlash2, adaptive | 84.7 | 2,717 / 2,534 / 2,319 | 54.2 / 51.2 | 183.5 |
| Radiance IQ4R-V4 + int8 head, R9700, adaptive | 93.4 | 2,809 / 2,552 / 2,327 | 61.0 / 54.1 | 167.0 |
| Radiance IQ4R-V4, both cards, vision in RAM, adaptive | 143.4 | 4,310 / 3,937 / 3,655 | 98.9 / 83.3 | 264.4 |
| **Radiance IQ4R-V4 + int8 head, both cards, vision in RAM, adaptive** | **152.3** | 4,284 / 3,942 / 3,667 | 92.2 / **98.6** | 257.0 |

What made the difference, in order:

1. **DFlash2**: 32.4 -> 84.4 tok/s (2.6x). Radiance draws 15 tokens, the only depth this drafter serves.
2. **int8 lm_head**: 84.4 -> 104.0. The W4A8 recipe keeps the head at bf16 (2.5 GiB read every step, by the target and
   the drafter's logit rerank). As int8 it costs no measurable quality (KLD 0.110715 against 0.110714).
3. **`draft-window: adaptive`**: same short-prompt decode, but at long context the fixed 15-token window costs more
   than it saves (21.9 tok/s at 59K, below the 30.7 with no drafter); adaptive keeps 58.7.
4. int8 KV: within noise (halves the KV cache).

Two cards: the W4A8 build will not start at tp 2 (no gfx1201 kernel for its form on the 128-row K/V slice), and the
IQ8R needs 17.9 GiB of static weights a rank where the 16 GB card can give 13.1 (it loads only with the vision tower in
RAM and the drafter off, at 37.6 tok/s). The IQ4R-V4 recipe is laid out for tp 2 (K/V trellis rows of 128). With the
vision tower on the cards its static weights fill the 16 GB card exactly (12.97 GiB of 12.97 claimable, no room for
KV); with `vision-tower-placement: ram` (3.24 GiB a rank, read over PCIe once an image) the cache gets 3.54 GiB a card,
524K tokens in all, enough for four 128K sessions or a 256K preset. Then two cards beat one by 1.6x at short prompts
and 1.8x at 58K, and prefill rises from ~2.8K to ~4.3K.

Two earlier llama.cpp runs are kept in `run-llama-first/` and `run-llama/` but are not used: they ran while the
dequantizer or a conversion had the CPU (the Q8_0 tensor split read 22 tok/s there against 34 idle). The first one also
ran before the iGPU was excluded (`-dev ROCm0,ROCm1`; llama.cpp lists the 9800X3D's iGPU as ROCm2, and the tensor split
crashed on it).

## Quality

[chat-kld.py](benchmarks/chat-kld.py), top-20, 32 chat prompts, 4,735 positions, reasoning effort low. No BF16 release
of the uncensored model exists, so the reference is AtomicChat's Q8_0 on llama.cpp (AtomicChat measures their Q8_0 at
KLD 0.0082 against BF16 Glimmer with the edit's own share included).

| Against the Q8_0 | Mean KLD | Median | 99% | Same top token |
|---|---:|---:|---:|---:|
| Radiance IQ8R | 0.0013 | 0.00005 | 0.016 | 98.9% |
| llama.cpp Q4_K_M | 0.036 | 0.0017 | 0.44 | 93.8% |
| Radiance W4A8 | 0.111 | 0.0070 | 1.28 | 88.9% |
| Radiance W4A8 + int8 head | 0.111 | 0.0071 | 1.27 | 88.9% |
| **Radiance IQ4R-V4** | **0.0252** | 0.0011 | 0.31 | **94.5%** |
| Radiance IQ4R-V4 + int8 head | 0.0252 | 0.0010 | 0.31 | 94.5% |

The IQ8R result shows the GGUF -> HF -> .rad path is clean; W4A8's drift is its recipe (int4 round-to-nearest per 128
columns, no importance matrix), where AtomicChat's Q4_K_M uses an imatrix. IQ4R-V4 (GPTQ, trellis codes after a
Hadamard rotation, calibrated MLP) cuts the W4A8's drift by 4.4x and lands 30% below the Q4_K_M. The int8 head costs
nothing measurable on either build. KLD was measured on one card; the two-card build serves the same weights.

## Where the files went

On barracuda: `llm-models/muse-glimmer/Muse-Glimmer-1.5-30B-Uncensored-GGUF/` holds the Q8_0, the BF16 mmproj, the LoRA,
README and SHA256SUMS (each checked by sha256 after the copy); their local copies are deleted. The Radiance builds stay
local (user, 2026-12-20: delete a model that can be downloaded again when space runs short, rather than moving builds):
the IQ4R-V4 + its sidecar and the template (`/mnt/fast/radiance-models/glimmer-uncensored`, served by the router preset), Meta's drafter and shard 12
(`~/hf-src/glimmer-1.5-*`). The W4A8 and its sidecar were deleted once IQ4R-V4 beat them on speed and quality
(user: "delete the w4a8"); `R=w4a8 ./convert.sh` rebuilds it. The Q4_K_M was deleted after its runs (download it again from AtomicChat). The IQ8R (36.5 GB)
was deleted as well, since it doesn't fit the cards with its drafter; to rebuild it, copy the Q8_0 back, run `gguf2hf.py`,
then `R=iq8r ./convert.sh` (~50 minutes in all). The rebuilt BF16 checkpoint (56 GB) and the IQ4R-V4 calibration
Grams (~92 GB) were deleted; `gguf2hf.py` remakes the checkpoint from the Q8_0 in a few minutes when the GGUF is cached,
and calib.sh the Grams in ~10.

## Not done

- Calibrating attention too: the captured Grams include each attention input, but the recipe as shipped calibrates
  only the MLP (attention and the drafter round to nearest after the rotation).
- Answer quality, refusals, tool calls and long-context recall on Radiance were not tested; vision only with one probe.

Scripts and results: [benchmarks/glimmer-uncensored-radiance/](benchmarks/glimmer-uncensored-radiance/).
