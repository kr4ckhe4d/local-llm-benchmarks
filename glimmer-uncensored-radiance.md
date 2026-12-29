# Muse Glimmer 1.5 Uncensored on Radiance (2026-12-20)

**No longer on the router:** on 2026-12-30 huihui's abliterated Glimmer took this one's place and its names ([huihui-glimmer.md](huihui-glimmer.md)). This build, its two sidecars and its config are on barracuda,
`llm-models/muse-glimmer/Muse-Glimmer-1.5-30B-Uncensored-radiance-iq4r/`. The page is kept as it was written.

The user asked to download AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF, convert it to Radiance, run it there and
look for any speed gain over llama.cpp, then move the model to barracuda. The model is Meta's Muse Glimmer 1.5 30B
([glimmer-cascade-3.md](glimmer-cascade-3.md)) with a rank-1 refusal-direction edit baked into every GGUF (AtomicChat's
card: no refusals on its held-out prompts, MMLU unchanged).

**Corrected 2026-12-24:** the quality figures of 2026-12-20 on this page were measured on one card. On both cards, as the router served it, Radiance misread about 1% of the
model's MLP and the drift was **0.067**, not 0.025: worse than the Q4_K_M. That is fixed, and coding turns are 1.8 times as fast as well:
[below](#faster-and-more-accurate-on-two-cards-2026-12-24).

**Result (2026-12-20):** Radiance is both faster and better than AtomicChat's own 4-bit GGUF, with the calibrated build. Radiance's
IQ4R-V4 recipe (GPTQ trellis codes, the MLP calibrated on 42,914 chat tokens captured with Radiance itself), with an int8
lm_head, on **both cards** with the vision tower in host RAM and Meta's DFlash2 drafter on the adaptive window, decodes
**152 tok/s** against **77.7** for AtomicChat's Q4_K_M on llama.cpp (2.0x; the router's stock Glimmer 1.5, Meta's INT4
+ DFlash-2, does ~85), prefills **~4K tok/s** against ~1.1K, and holds **99 tok/s at 58K tokens** against 40. Its drift
from the Q8_0 is below the Q4_K_M's: chat KLD **0.025** against 0.036, 94.5% against 93.8% same top token (on one card; see
the correction above). Images still work (vision probe 5/5 in 1.0 s).

**On the router** as `muse-glimmer-1.5-uncensored-radiance-iq4r-256k`, from 2026-12-20 to 24 in this setup (aliases glimmer-uncensored,
glimmer-1.5-uncensored, muse-glimmer-1.5-uncensored; [its last config](benchmarks/glimmer-uncensored-radiance/preset-20261224.yaml)):
both cards, vision tower in RAM, adaptive window, 256K, prefix cache 8 GiB, Meta's sampling (temp 1.0, top-p 0.95,
top-k 64). Through the router: 140.7 tok/s decode (engine-bench, effort low), and 5/5 facts recalled from a
244,757-token prompt (prefill 2,537 tok/s, then 76 tok/s decode). Recall needs `needle.py --recall-tokens 4096`: with
the default 200 the reasoning found all five and the answer stopped at "D:" (3/5). No effort, `none` and `minimal` all
get low (`reasoning-effort-map`), checked: 46-47 tokens for a one-line sum against 165 at high. The KV cache is 3.80 GiB
a card, 565,920 tokens: 2.2 full-length sessions at 256K.

The first 4-bit build, Radiance's data-free W4A8 recipe, was fast on one card (~104 tok/s) but drifted 3x as far as
the Q4_K_M (KLD 0.111); the 8-bit IQ8R matched the Q8_0 (KLD 0.0013) but does not fit these two cards with its drafter.

## Faster, and more accurate on two cards (2026-12-24)

The user asked whether Glimmer could be made faster too, after [Mistral 5 Nano](mistral5-nano-radiance.md#faster-234-toks-on-coding-turns-up-from-121-2026-12-23)
the day before. With the same model file it now writes coding turns **1.8 times as fast** (95% interval 1.63 to 1.99), and a follow-up turn
starts in 0.33 s instead of 0.56. Checking the answers turned up a bug in Radiance that had made this model less accurate on two cards since
2026-12-20. It is fixed here too: the drift from the Q8_0 falls from 0.067 to **0.025**.

It is **on the router since 2026-12-24** (user: "Yes replace"), under the same names ([config](benchmarks/glimmer-uncensored-radiance/preset-20261224.yaml), [checks](#on-the-router-since-2026-12-24)).

| | setup of 2026-12-20 | **new setup** |
|---|---:|---:|
| Writing, coding turns (prompts of ~18K tokens) | 122 tok/s | **218 tok/s** |
| Writing, long coding sessions (~66K tokens) | 155 tok/s | **300 tok/s** |
| agent-eval's 8 hardest tasks x3, thinking on (effort `xhigh`) | not run | **24/24**, 2.6 min a run |
| One step | 24.9 ms | 21.0 ms |
| Tokens a step (accepted drafts included) | 3.04 | 4.59 |
| First token of a follow-up turn | 0.56 s | 0.33 s |
| Reading an uncached conversation (~18K tokens) | 3,926 tok/s | 4,110 tok/s |
| Standard test, greedy, short prompts | 154 tok/s | 183 tok/s |
| ... 30K tokens deep | 94 tok/s | 116 tok/s |
| ... 58K deep | 90 tok/s | 96 tok/s |
| Reading a 58K-token prompt | 3,684 tok/s | 3,789 tok/s |
| Four requests at once, total | 301 tok/s | 304 tok/s |
| KLD against the Q8_0 (lower is closer) | 0.0673 | **0.0251** |
| Same top token as the Q8_0 | 91.8% | **94.6%** |

How it was measured: "coding turns", the step and the first token come from [replay-bench.py](benchmarks/mistral5-nano/radiance/replay-bench.py), which sends saved
agent-eval conversations again: the 8 hardest tasks from three saved runs of Mistral 5 Nano, six turns in a row from the middle of each, up to 800 tokens
a reply, thinking at effort `high`, the preset's own sampling, 144 replies a setup. Glimmer therefore continues another model's sessions. The long sessions are
Cascade 3's (26K to 103K tokens), three turns near the end of each, 24 replies. "Standard test" is [engine-bench.py](benchmarks/radiance-q6/engine-bench.py), greedy, effort `low`,
one run. All with both cards and the 256K window, on the same day.

### The bug: Radiance cut the MLP through a chain of codes

Until now the KLD had only been measured on one card, on the wrong assumption that the same weights give the same answers on two. They did not:

| Same model file, against the Q8_0 | Mean KLD | Same top token |
|---|---:|---:|
| R9700 alone | 0.0252 | 94.5% |
| Both cards, Radiance 2.9.0 and 2.13.0 as released (what the router served) | 0.0673 | 91.8% |
| **Both cards, patched** | **0.0251** | **94.6%** |
| llama.cpp Q4_K_M, for scale | 0.036 | 93.8% |

Measured against the one-card run instead of the Q8_0, the two-card KLD is 0.045 as released and 0.0007 patched.

- **Cause.** The 4-bit format stores a matrix's rows in chains: a value is decoded from its own code and the three before it, and every chain is closed on itself. Glimmer's
  gate and up matrices have 19,968 rows each, 39 chains of 512. On two cards each card takes half, 19.5 chains, so the cut falls inside a chain, and each card reads one of the two
  matrices with its chains half a chain out of place: the first rows of every chain come out wrong. Decoding the model file the way each card reads it gives 234 wrong MLP units of 19,968 (1.2%) in each of the 52 layers, and none with the fix
  ([count-wrong-rows.py](benchmarks/glimmer-uncensored-radiance/count-wrong-rows.py), [output](benchmarks/glimmer-uncensored-radiance/count-wrong-rows.txt)).
  Radiance checks that a card's rows are whole chains, but only for gate and up together (39 again), so it loads without a word.
- **Fix.** Cut at a whole chain, 20 for one card and 19 for the other: [glimmer-whole-runs.patch](benchmarks/glimmer-uncensored-radiance/glimmer-whole-runs.patch), a few lines
  in the Glimmer plugin. [build-plugin.sh](benchmarks/glimmer-uncensored-radiance/build-plugin.sh) compiles that one file against the 2.13.0 release (45 s) and makes the image
  `radiance:glimmer-whole-runs`. The model file stays as it is and no speed is lost.
- **Who has it.** Any Glimmer in this format (Radiance's own `museglimmer-30b-iq4r-v4` recipe, chains of 512) on two cards. Not the other models on the router: the experts of Qwen4,
  Inkling and Cascade are cut at whole chains, and Mistral 5 Nano, Gemma and the 8-bit Qwen4 builds store no chains.
- **Reported** to Radiance on 2026-12-24 as [pull request 1718](https://codeberg.org/StillDeadcode/radiance/pulls/1718), with the fix and a unit test. Not merged as of that day.

### Where the speed comes from

One change after another, each on the same 144 replies, good to about ±4% in tok/s and closer in ms:

| Change | Writing, tok/s | ms a step | tokens a step |
|---|---:|---:|---:|
| setup of 2026-12-20 | 122 | 24.9 | 3.04 |
| Radiance 2.13.0, same settings | 148 | 22.0 | 3.25 |
| + the drafter's output layer at 2 bits | 161 | 19.9 | 3.22 |
| + coupled drafts | 206 | 20.6 | 4.24 |
| + confidence decides how many, copied text, nearest resume | 209 | 21.0 | 4.39 |
| **+ the MLP cut fixed: the new setup** | 218 | 21.0 | 4.59 |

- **Coupled drafts** gain the most, 28% (`draft-coupling`, `draft-verify: traversal`): the drafter samples its guesses, and the check is made so that a guess and the model's own draw
  agree as often as possible. The odds of every word stay the model's.
- **Radiance 2.13.0** (2.9.0 before) gains 21%. It sends each step to the cards as one chain of work, which its author measured on this model
  ([PR 1500](https://codeberg.org/StillDeadcode/radiance/pulls/1500)): 22.1 ms a step with it, 23.5 without (24 replies). By default it also copies long repeats from earlier in the conversation as drafts.
- **The drafter's output layer at 2 bits** gains 9%. Meta's DFlash2 drafter uses a copy of the model's own output layer, and our file held that copy at 16 bits: 2.5 GiB that the
  cards read on every step. An add-on file (`weight-sidecar`) now carries it at 2 bits, 0.34 GiB ([fast-heads.recipe](benchmarks/glimmer-uncensored-radiance/fast-heads.recipe),
  80 s to write). At temperature 0, where every setup writes nearly the same text, both copies land 5.23 tokens a step and the 2-bit one takes 2.0 ms less.
- **The last settings do not show in the writing speed** (+1%, noise), but they cost nothing. `draft-depth: adaptive` (stop 0.05) checks the drafter's 15 guesses only as far as its
  own confidence reaches: a checked guess costs ~0.3 ms and a token saves ~5 ms, so even unlikely ones are worth checking. `draft-suffix` (up to 15 tokens) copies what followed the
  last 6 tokens the previous time they occurred. `prefix-resume: nearest` is what makes follow-up turns start sooner: they re-read ~900 tokens instead of ~1,900.
- **The fixed cut** adds 4%, also inside the noise.

What is left is mostly fixed: about 60% of a step is reading the model's own 4-bit layers, and both cards already run at their power limits (330 and 300 W).

### Tried and not used

| | Result |
|---|---|
| Block verification with the adaptive window (spizzerp's setting) | 201 tok/s against 209 on the same 144 replies and 270 against 289 in long sessions, both unpatched: not proven (95% interval 0.95 to 1.13) |
| All 15 drafts checked on every step | 4.50 tokens a step but 22.4 ms: 201 tok/s against 207 (48 replies): inside the noise |
| 7 drafts instead of 15 | 0.7 ms less a step, 3.4 tokens instead of 3.7 (24 replies) |
| 8-bit attention cache | 21.3 ms a step against 20.6 |
| Copying from 4 matching tokens, or cutting copies earlier (score 0.3) | 210 and 220 tok/s against 225 (48 replies): inside the noise |
| The drafter at 8 bits instead of 3-4 ([draft-i8.recipe](benchmarks/glimmer-uncensored-radiance/draft-i8.recipe)) | the same 5.2 tokens a step at temperature 0, 0.8 ms longer; its test file is deleted |
| 3-bit main layers | not built: other people's builds gain 8-13% and drift twice as far |
| [PR 1657](https://codeberg.org/StillDeadcode/radiance/pulls/1657), faster attention for the sliding-window layers | not built: it promises 10% on one card, but all attention is ~1.1 of 21 ms here |

Settings and ideas came from other Glimmer 1.5 builds on Hugging Face: [spizzerp](https://huggingface.co/spizzerp/muse-glimmer-1.5-r9700-radiance) (block verification),
[dannybastos](https://huggingface.co/dannybastos/Muse-Glimmer-1.5-30B-IQ4R-S-V4-DFlash2-Radiance) (int8 head, coupling) and
[magiccodingman](https://huggingface.co/magiccodingman/Muse-Glimmer-1.5-30B-INT4-QAD-IQ4R-V4) (204.6 tok/s on two R9700s with the plain weights, another test).

### Do the answers hold?

- **Closeness**: the KLD table [above](#the-bug-radiance-cut-the-mlp-through-a-chain-of-codes).
- **Drafting does not change what is sampled**: 400 samples each of four open-ended prompts at temperature 1, with drafts (19,920 accepted) and without, cannot be told apart
  (p = 0.09 to 0.68, [sample-check.py](benchmarks/mistral5-nano/radiance/sample-check.py)). The same test does tell the released engine from the patched one (p down to 0.0005 or less).
- **Images and tools**: the probe image is read right (code, three shapes, the sum), and two tool calls in one reply come back parsed and are used.
- **Recall**: 5 of 5 facts at 119K and at 240K tokens, before and after; writing there goes from 65 to 85 tok/s.
- **Thinking levels**: a request naming no effort thinks as little as `low` (712 characters on a sample question), `xhigh` seven times as much, and earlier thinking stays in the prompt.
- **Coding**: all 24 runs of agent-eval's 8 hardest tasks pass at effort `xhigh`, the template's top level, 2.6 min a run and 197 tok/s over all of them. Qwen4 and Mistral 5 Nano pass
  all 24 as well, in 1.3 and 1.0 min: [agent-eval.md](agent-eval.md#thinking-on-the-8-hardest-tasks-2026-12-23-to-30-qwen4-mistral-5-nano-and-both-glimmers-solve-all-24-runs). The setup of 2026-12-20
  was not run on them, so what the bug cost there is unknown.

### On the router since 2026-12-24

The preset names Radiance 2.13.0 with the fix (`router-image: radiance:glimmer-whole-runs`, a local image: build-plugin.sh makes it again). Names, sampling and effort rules did not change. The
setup before it is kept as [preset-20261220.yaml](benchmarks/glimmer-uncensored-radiance/preset-20261220.yaml); it needs the old sidecar, which is still on disk. Through the router
([results](benchmarks/glimmer-uncensored-radiance/router-20261224/)):

| | setup of 2026-12-20 | since 2026-12-24 |
|---|---:|---:|
| Coding turns, first set of 48 replies | 119 tok/s (not through the router) | **220 tok/s** |
| Standard test, greedy, short prompts (`engine-bench.py`) | 141 tok/s | **184 tok/s** |
| 700-token code prompt, greedy (`throughput-test.py`) | not run | 283 tok/s |
| ... 32K tokens deep | not run | 262 tok/s |
| Writing after a ~240K-token prompt | 76 tok/s | **85 tok/s** |
| Loading | not noted | 5 s |

- **Vision, tools, recall:** the probe image read right, two parallel tool calls made and used, 5 of 5 facts from a 239,704-token prompt.
- **Thinking levels:** no effort, `none`, `minimal` and `low` send the same prompt and get the same 99 tokens of thinking on a two-part puzzle; `medium` 296, `high` 486, `xhigh` 487, all right.
  `max` is refused (HTTP 400), since Glimmer's template has no such level.
- **Idle unload** ([router-idle.sh](benchmarks/mistral5-nano/radiance/router-idle.sh), with the limit cut from 900 s to 20): a 34 s reply was not cut short, the model unloaded 24 s after it, all VRAM
  and RAM came back, and the next request loaded it again.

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
Depth = 256 tokens after a wikitext prompt of that length. These are the figures of 2026-12-20; the two-card rows ran
with the misread MLP, which does not change what a step costs.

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
nothing measurable on either build. All rows are from one card. On both cards the same IQ4R-V4 file measured 0.067 and 91.8% until
[the bug](#the-bug-radiance-cut-the-mlp-through-a-chain-of-codes) in Radiance's two-card split was fixed on 2026-12-24; with the fix it measures 0.025 and 94.6%.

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
- Refusals were not tested on Radiance; vision only with one probe. Tool calls, long-context recall and coding were tested on 2026-12-24.

Scripts and results: [benchmarks/glimmer-uncensored-radiance/](benchmarks/glimmer-uncensored-radiance/).
