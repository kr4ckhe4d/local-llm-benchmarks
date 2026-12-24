# Mistral 5 Nano on Radiance, with the experts split unevenly across the two cards (2026-12-19)

Radiance has served Mistral 5 Nano since 2.11.0 (2026-12-19), from PR #1394 on Codeberg (`mistrallarge5`, by hazyumps). This
page starts from that port, built a few hours before the merge with one change of ours, and measures it on this PC's two cards: the
RX 9070 XT (16 GB) and the R9700 (32 GB). Since 2026-12-23 the stock 2.13.0 release does the same job faster.

**Summary.** Radiance plans one VRAM split for both cards from the smaller one, so with the port's even split of
experts the R9700 used only 15 of its 32 GB. Two changes fix that:

- **Per-card headroom.** Setting `memory: {card-headroom-mib: {0: 512}}` turns on a Radiance feature (since 2.3.0)
  that lets the bigger card fill the room above the smaller card's with resident experts. It needs `placement: expert_tiered`.
- **An uneven expert split.** Our patch lets the port take `expert-split` (already in Radiance for DeepSeek V4.1,
  ERNIE and GLM). `"160,352"` puts 160 of the 512 experts on the 9070 XT and 352 on the R9700.

Together they take decode from 98.8 to **121 tok/s** and prefill at 30K from 3,003 to **5,550 tok/s**, at no
measurable quality cost (KLD against llama.cpp's Q8 0.0037 against 0.0035 for the even split, same top-1). For
comparison, llama.cpp's Q8 on the router decodes 31.5 tok/s and prefills ~690 (see [mistral5-nano.md](mistral5-nano.md)).
It went on the router on 2026-12-19 with the short names (see Router preset).

**Faster since 2026-12-24** ([below](#faster-234-toks-on-coding-turns-up-from-121-2026-12-23)): stock Radiance 2.13.0 with new draft settings, and the model file converted again with no
layer left at 16-bit, write **234 tok/s** on coding turns (from 121) and 194 in the standard test (from 125), and a follow-up turn starts in 0.19 s instead of 0.44. This is what the router serves now.

**As a coding agent it ties Qwen4** (2026-12-23): at effort `high` it solves all 24 runs of agent-eval's 8 hardest tasks, as Qwen4 does,
at 1.9 min a run against 1.3 ([below](#coding-at-effort-high-2026-12-23)). On the faster setup it still passes all 24, at 1.0 min a run, as fast as Qwen4.

## Faster: 234 tok/s on coding turns, up from 121 (2026-12-23)

The user asked for ways to make NemoChonk faster. Two things worked, and together they write coding turns 1.9 times as fast: stock Radiance 2.13.0
with new draft settings (121 to 211 tok/s), and converting the model file again, because ours still held some layers at 16-bit (to 234).
A follow-up turn starts in 0.19 s instead of 0.44, and prompts are read 46% faster. The experts are still Mistral's own bytes.

**On the router since 2026-12-24** ([radiance/mistral5-nano-iq8r.yaml](radiance/mistral5-nano-iq8r.yaml)), after the user's OK. Through the router it measures the same: 236 tok/s on coding turns
(see [Router preset](#router-preset)).

| | setup of 2026-12-19 | new settings, same file | **new setup: file converted again** | new settings, 3-bit build |
|---|---:|---:|---:|---:|
| Writing, coding turns | 121 tok/s | 211 tok/s | 234 tok/s | 246 tok/s |
| Writing, over 24 whole coding runs (about 500 replies) | 118 tok/s | 203 tok/s | 221 tok/s | – |
| One step | 17.6 ms | 12.3 ms | 11.5 ms | 10.9 ms |
| Tokens a step (accepted drafts included) | 2.12 | 2.60 | 2.70 | 2.67 |
| First token of a follow-up turn | 0.44 s | 0.21 s | 0.19 s | 0.17 s |
| Reading an uncached conversation (~18K tokens) | 5,445 tok/s | 7,000 tok/s | 7,969 tok/s | 9,494 tok/s |
| Standard test, greedy, short prompt | 125 tok/s | 186 tok/s | 194 tok/s | 219 tok/s |
| ... 30K tokens deep | 113 tok/s | 163 tok/s | 199 tok/s | 220 tok/s |
| ... 110K deep | 126 tok/s | 162 tok/s | 187 tok/s | 161 tok/s |
| ... 180K deep | 97 tok/s | 133 tok/s | 150 tok/s | 170 tok/s |
| Four requests at once, total | 292 tok/s | 364 tok/s | 411 tok/s | 441 tok/s |
| KLD against llama.cpp's Q8 (lower is closer) | 0.0037 | 0.0038 | 0.0042 | 0.0166 |

How it was measured: "coding turns", the step, the first token and the uncached conversation come from
[replay-bench.py](benchmarks/mistral5-nano/radiance/replay-bench.py), which sends saved agent-eval conversations again: the 8 hardest tasks, three turns in
a row from the middle of each, up to 400 tokens a reply, thinking at effort `high`, the router's own sampling, 72 replies a setup. The whole coding runs
are the server's own log of the agent-eval runs ([log-speed.py](benchmarks/mistral5-nano/radiance/log-speed.py)). "Standard test" to "Four requests" is
[engine-bench.py](benchmarks/radiance-q6/engine-bench.py), one run each. All with the 256K window.

### Where the speed comes from

| Change | Writing, tok/s | ms a step | tokens a step | passes |
|---|---:|---:|---:|---:|
| the setup of 2026-12-19: fork build of 2.10.1, two drafts a step | 120.5 | 17.6 | 2.12 | 3 |
| stock 2.13.0, same settings, `per-card-budget: on` | 165.6 | 12.3 | 2.04 | 1 |
| + coupled drafting (`draft-coupling`, `draft-verify: traversal`) with a general word list | 192.3 | 11.3 | 2.17 | 1 |
| + up to 3 drafts, stopping when the draft head is unsure (0.45) | 204.7 | 12.4 | 2.54 | 1 |
| + drafts copied from earlier text when it repeats (`draft-suffix`) | 209.7 | 12.5 | 2.63 | 1 |
| + FP8 attention cache, the release's own format | 200.0 | 12.4 | 2.48 | 1 |
| + a word list ranked on this PC's code and agent runs, and session snapshots for quicker follow-ups | 211.3 | 12.3 | 2.60 | 3 |
| + the file converted again | 236.2 | 11.4 | 2.69 | 3 |
| **the new setup: the same, drafting with the file's own 2-bit head instead of a word list** | 234.4 | 11.5 | 2.70 | 3 |

Rows marked 3 pool three passes, the others are one pass of 24 replies. Replies are sampled, so every pass writes
different text: the old setup's three read 119 to 122, the new settings on the old file 204 to 217, the new setup 233 to 235. The time a step takes is steadier
(within 1% between passes). The suffix, FP8 and word-list rows cannot be told apart from each other. FP8 stays because the model's own config
asks for it and the same memory then holds 1.6 times as many tokens; copied drafts stay because they cost nothing.

- **Stock 2.13.0** (out the same day) overlaps the sums between the cards with other work, and needs less fixed VRAM (2.4 against 3.2 GiB a
  card), which goes to resident experts. It is the first release to take an uneven split for this model (`160,352`), and `per-card-budget: on` sizes each card by its
  own memory, so the fork build of 2.10.1 is no longer needed.
- **Coupled drafting** draws the draft and the real token from the same dice, so on sampled text more drafts are accepted, and the output keeps the same distribution
  (checked, see Checks). It needs either a 2-bit copy of the output head or a list of words it may draft (`draft-vocab`); either way the full model decides every token.
- **Which words it may draft** hardly matters. A list ranked on this PC's code and agent runs ([draft-vocab-rank.py](benchmarks/mistral5-nano/radiance/draft-vocab-rank.py):
  49,152 entries, covering 99.4% of what NemoChonk wrote on these tasks, which were left out of the ranking) gave 236 tok/s, the 2-bit head inside the new file 234. The new
  setup uses the head: no extra file, and nothing tuned to code.
- **Converting the file again.** The file served until 2026-12-24 came from the port's first recipe, which left two shared layers of every expert
  block (`ffn_latent_out`, `ffn_down_shexp`) and the whole drafting layer at 16-bit. Reading weights from VRAM is most of a step, so twice the bytes is
  about twice the time. Radiance has since changed the recipe of the same name to store them at 8-bit like the other main layers, which also lets the engine split
  `ffn_latent_out` between the cards and merge operations. [convert.sh](benchmarks/mistral5-nano/radiance/convert.sh) makes the new file from Mistral's release. In both files the experts are the same: 800 pieces
  compared (of 29,696) match byte for byte.

### Where a step's time goes

The engine's own profile (`profile-ops`), both with the new settings. It runs one operation at a time, so the totals are above a
real step's 12.3 and 11.4 ms.

| ms a step, 9070 XT / R9700 | old file | new file |
|---|---:|---:|
| experts (28 layers + the drafting layer's) | 4.0 / 6.1 | 3.3 / 5.4 |
| main layers stored at 8-bit | 3.3 / 3.2 | 4.4 / 4.3 |
| **layers still at 16-bit** | **2.1 / 2.1** | **0.1 / 0.1** |
| adding up the two cards' results, waiting included | 4.4 / 2.3 | 4.5 / 2.3 |
| output head and draft head | 1.1 / 1.1 | 1.1 / 1.1 |
| everything else | 4.0 / 3.9 | 1.7 / 1.7 |
| all operations | 18.7 / 18.7 | 15.0 / 14.9 |

"Everything else" shrinks because the engine can merge steps once every layer is 8-bit. The experts' line differs partly by chance: each profile covers
32 to 64 steps of its own text.

### Smaller builds: not used

- **3-bit experts** (danielcherubini's published [`iq3r-s`](https://huggingface.co/danielcherubini/NemoChonk-Nano-95B-A7B-Preview-Radiance), last column of the first table) write only 5% faster. They read prompts
  faster and need 10 GiB less RAM, but the answers move 4 times as far from the reference (KLD 0.0166 against 0.0042).
- **6-bit main layers, and 2-bit experts in the drafting layer** ([recipe](benchmarks/mistral5-nano/radiance/nemochonk-nano-iq6r-d2.recipe), no calibration): KLD 0.0074, and the speed is erratic. The
  first pass ran at 252 tok/s, the same replies on a fresh server at 199, and five other passes at 159 to 175, with both cards at full clock and
  almost nothing read from RAM. The cause was not found. The 8-bit file gave 226 tok/s both times on the same replies.

### Sharing the experts out by use: not worth it

Both cards run at about 3.3 GHz with the same memory speed on these turns, but the 9070 XT does only 31% of the expert work, because the split is by
number: 160 of a layer's 512 on it, 352 on the R9700, and each layer waits for the slower card. An engine change
([expert-balance.patch](benchmarks/mistral5-nano/radiance/expert-balance.patch), against v2.13.0) deals them out by how often they are used instead, from usage recorded on the
13 agent-eval tasks that are not in the speed test, and reads the router in the same order, so every token still gets the same experts.

| Experts on the 9070 XT, how chosen (old file) | Its share of the expert work | Read from RAM a step | ms a step | tok/s |
|---|---:|---:|---:|---:|
| 160, by number (three passes) | 31% | 23 MiB | 12.3 | 211 |
| 160, by use, 87 busy ones | 38% | 14 MiB | 12.2 | 216 |
| 160, by use, 100 busy ones | 40% | 16 MiB | 12.1 | 216 |
| 192, by use, 100 busy ones | 39% | 27 MiB | 12.3 | 216 |
| 144, by use, 87 busy ones | 37% | 17 MiB | 12.2 | 211 |

The work moves as planned, but a step gets at most 1.6% shorter on the old file and 2.5% (one pass) on the new one. Not worth an engine build of our own.

### What else made no difference

- **Splitting the experts differently**: 128, 144 or 176 on the 9070 XT gave 200 to 204 tok/s against 200 on the old file; on the new one 176 gave 228 (one pass) against 236.
  160/352 stays because it reads prompts fastest.
- **Telling the engine which experts are busiest**, or pinning them: 1% or less.
- **Deeper drafts**: up to 4 gave 202.5; the engine authors' own settings (up to 7 deep) 210.0, and 215.0 and 197.8 with looser cut-offs.
- **Longer copies from earlier text** (10 tokens) 212 to 215; **a shorter word list** (16K) 219.7. One pass each, inside the noise.
- **Reading prompts in 4,096-token pieces**: 11% faster on uncached prompts (7,750 against 7,000 tok/s, old file), nothing on writing. Not used: it takes VRAM from the experts.

### Ruled out without a test

- **Cutting every expert across both cards** (`expert-split: width`), 7% faster on two equal cards by danielcherubini's measurements. It only cuts in half, and half
  of every expert does not fit on the 9070 XT: our usage counts put the extra RAM reads at about 3.7 ms a step.
- **The DFlash2 drafter**: danielcherubini measured 102 tok/s with it against 129.7 with coupled MTP on sampled agent traffic.
- **Fetching the next layer's experts early**: the engine turns it off with two or more cards. **Cold experts on the CPU**: not for this file's expert format yet
  ([PR #1552](https://codeberg.org/StillDeadcode/radiance/pulls/1552)).
- **A compressed link between the cards** (`tp-wire: wht6`): lossy, and only for long messages, so it would speed up reading prompts. One
  conversation's writing steps are below its size floor and stay exact.
- **Power limits**: Radiance's rig guide measured under 1% between 210 W and 300 W on the R9700.

### Checks

- **Accuracy:** KLD 0.0042 against llama.cpp's Q8 (top-1 agreement 97.7%), against 0.0037 (98.2%) for the setup it replaces. For scale:
  two ways of splitting the old file between the cards differ from each other by 0.0043 (see Quality).
- **Drafting does not change the odds:** 300 samples of each of four open prompts at temperature 1, with drafting on and off, cannot be told apart
  ([sample-check.py](benchmarks/mistral5-nano/radiance/sample-check.py), permutation test, p = 0.09, 0.54, 0.78 and 0.17).
- **Image, tools and long context:** the probe image read right (`PROBE-770487`, three shapes, 42), two parallel tool calls made and answered from, and 5 of 5
  planted facts found in both a 118K-token and a 251K-token prompt.
- **Coding at effort `high`:** 24 of 24 runs of agent-eval's 8 hardest tasks pass, 1.0 min a run against 1.9 before ([below](#coding-at-effort-high-2026-12-23)).
- **Thinking levels** act as before: a request naming none gets `low`, `medium` means `high` and `xhigh` means `max` ([results](benchmarks/mistral5-nano/radiance/run-20261223-speed/effort-v2-q2.txt)).
- **Idle:** 0% busy on both cards, 18 W (R9700) and 8 W (9070 XT).

Scripts: [speed-sweep.py](benchmarks/mistral5-nano/radiance/speed-sweep.py) (one server per setup), [prof-table.py](benchmarks/mistral5-nano/radiance/prof-table.py). Results: [run-20261223-speed/](benchmarks/mistral5-nano/radiance/run-20261223-speed/).

## Build (2026-12-19)

- **Source:** hazyumps' branch `mistrallarge5` at `8883f39b` (on Radiance 2.10.1), plus two local commits on the fork
  branch `mistral5-expert-split` in `~/code/radiance` (worktree `~/code/radiance-m5`; pushed to kr4ckhe4d/radiance on GitHub):
  - `934cb9dd` `mistrallarge5: honour expert-split`: `NemoChonkMoe::expert_window` takes the setting and calls
    `rad_expert_split` (even counts, as the MoE GEMM's two parity tables need) instead of always dividing 512 by the
    card count. The shared MoE block it feeds already handles uneven runs (GLM uses it).
  - `80d85ae1`: the port's unit test calls the new signature, and checks uneven splits (`160,352`, three ranks) and
    refusals (a list that does not sum to 512, an odd count).
- **Image:** `docker/build.sh -t gfx1201` gives `radiance:80d85ae191e2` (deleted on 2026-12-24, with the container). All 221 host tests passed. The build fetches
  ffmpeg's source from ffmpeg.org, which reset the connection three times; a retry got it.
- **Container:** Mistral's own release (`mistralai/NemoChonk-Nano-95B-A7B-Preview`, 59 GB, downloaded to `~/hf-src/nemochonk-nano` and deleted on 2026-12-19 after the conversion),
  tokenizer from `tools/tekken_to_hf.py`, converted with the port's `nemochonk-nano-iq8r-head.recipe` (8-bit trunk and LM
  head, experts kept as Mistral's MXFP4 bytes, vision tower and MTP head included): 59.5 GB in
  `/mnt/fast/models/mistral5-nano-rad/`, converted in under 3 minutes.

## Speed

`tp: 2` (9070 XT = rank 0, R9700 = rank 1), `placement: expert_tiered`, vision tower in RAM, bf16 KV, 128K window,
MTP 2 (the port's recommended depth). `engine-bench.py`: four 512-token decodes, a cold 30K prefill, and decode 30K deep.
One run each, so a few tok/s is noise. Script: [split-test.sh](benchmarks/mistral5-nano/radiance/split-test.sh).

| Setup | R9700 VRAM | Decode | Prefill at 30K | Decode at 30K deep |
|---|---:|---:|---:|---:|
| even split (upstream's way) | 15.0 GB | 98.8 | 3,003 | 74.7 |
| even + card headroom | 31.9 GB | 107.4 | 3,072 | 89.6 |
| 128 / 384 + headroom | 31.9 GB | 117.1 | 4,512 | 118.5 |
| 144 / 368 + headroom | 31.9 GB | 118.1 | 5,029 | 112.6 |
| **160 / 352 + headroom** | 31.9 GB | **121.2** | **5,547** | 114.7 |
| 160 / 352, 48 GiB host pool | 31.9 GB | 121.3 | 5,559 | 113.3 |
| 176 / 336 + headroom | 31.9 GB | 117.5 | 5,418 | 117.5 |
| 192 / 320 + headroom | 31.9 GB | 119.2 | 4,758 | 98.3 |

The 9070 XT used ~15.6 GB in every setup. Headroom alone helps less than it looks like it should: under expert
parallelism each card runs its own experts, so the step still waits for the 9070 XT, which streams just as many experts
from RAM as before. Moving experts to the R9700 is what shortens the slow card's work. At 160/352 the two cards leave
about the same amount of their experts in RAM (6.0 and 6.8 GiB), which is why that split wins.

With the default 40 GiB host pool Radiance warned that one full 128K sequence's cache would leave the 9070 XT short of
room for the experts the pool cannot hold. A 48 GiB pool (`host-pool-mib: 49152`) removes the warning at the same speed;
it locks 55 GiB of the 123 GiB of RAM.

## Quality

- **KLD** ([chat-kld.py](benchmarks/chat-kld.py), 32 prompts, 4,992 teacher-forced positions, top-20, MTP off), against
  llama.cpp's UD-Q8_K_XL (the same MXFP4 experts with a BF16 trunk, the closest thing to the release here):

  | | Mean KLD | Same top-1 |
  |---|---:|---:|
  | even | 0.00351 | 98.06% |
  | even, second run | 0.00352 | 98.04% |
  | 160 / 352 | 0.00374 | 98.20% |

  The two Radiance splits are equally close to the reference. Against each other they differ more (KLD 0.0043) than the
  even split does from a second run of itself (0.0002, Radiance's run-to-run noise). The cross-card sums are exact
  (`tp-wire: exact`), so this is most likely where each card's partial sum of its experts is rounded before the cards'
  results are added: moving experts moves those rounding points. It is noise of the same size as the 8-bit trunk's, not a
  drift away from the reference.
- **MTP on/off:** on the 160/352 split, greedy replies with the MTP drafter on and off were identical on all four test
  prompts. (On the PR, a tester saw greedy output change with MTP; a missing fix was found for part of that.)
- **Needle:** 5/5 at ~119K tokens on 160/352 with MTP 2 (prefill ~25 s).

## Router preset

`mistral5-nano-radiance-iq8r-256k` (aliases `mistral5-nano`, `mistral-5-nano`, `nemochonk-nano` and the old `-128k` name), config
[radiance/mistral5-nano-iq8r.yaml](radiance/mistral5-nano-iq8r.yaml). On 2026-12-24 it moved to the [faster setup](#faster-234-toks-on-coding-turns-up-from-121-2026-12-23):
stock Radiance 2.13.0, named by the yaml's `router-image:` line (most Radiance presets stay on the 2.9.0 release), and the file converted again. The name,
aliases, sampling and effort rules did not change. Through the router ([results](benchmarks/mistral5-nano/radiance/router-20261224/), and
[those of 2026-12-19](benchmarks/mistral5-nano/radiance/router/)):

| | 2026-12-19 | since 2026-12-24 |
|---|---:|---:|
| Coding turns (`replay-bench.py`, one pass) | 121 tok/s (three passes, not through the router) | **236 tok/s** |
| 700-token code prompt, greedy (`throughput-test.py`) | 123.9 tok/s | **201.4 tok/s** |
| ... 32K tokens deep | 105.6 tok/s | **187.1 tok/s** |
| Loading | ~16 s | 13 s |
| Locked RAM | 55 GiB | 63 GiB |

Loaded, it holds 31,987 MiB on the R9700 and 15,667 on the 9070 XT, 679 of them the desktop's.

- **Vision and tools:** read the probe image right (`PROBE-770487`, the three shapes, 7 + 35 = 42) and made two parallel
  `get_weather` calls, then answered from the results.
- **Effort:** Mistral 5 has no thinking-off level; `low` is its least. A request naming no effort gets `low`
  (`chat-template-kwargs`), and `none` / `minimal` render `low` too (the port's rule); `medium` maps to `high`, `xhigh` to
  `max`. On a two-part puzzle: no effort, `none` and `low` 74 reasoning tokens, `medium` and `high` 169, `xhigh` and `max` 287, all right.
  `thinking-check.py` therefore marks the three "thinking off" rows (no field, `none`, Anthropic without thinking) as
  thinking (~66 characters); on llama.cpp the router's zero thinking budget cuts the thinking off instead.
- **Idle unload** ([router-idle.sh](benchmarks/mistral5-nano/radiance/router-idle.sh), with the limit cut from 900 s to 20): a 42 s reply was not cut short, the
  model unloaded 23 s after it, all VRAM and RAM came back, and the next request loaded it again.

The setup before ran the fork image `radiance:80d85ae191e2` with a bf16 cache and two drafts a step; its yaml is in git history (commit `6dac7b3`). Its model file
(59.5 GB) and image were deleted on 2026-12-24 (user: "Delete them"). Going back means downloading Mistral's release again, building the fork branch and converting with its recipe ([Build](#build-2026-12-19)).

## The other Radiance presets

Only the headroom half applies elsewhere. Qwen4 and Inkling cut every expert across both cards (by column blocks, so a
token's picks never leave one card waiting on the other), so `expert-split` does nothing for them. Inkling at 128K and
Gemma 4 12B already fit in VRAM, and Qwen3.8-27B is dense on the R9700 alone. That leaves the Qwen4 presets, which
keep experts in a host pool. Their `auto` placement resolves to `expert_tiered`, but the headroom code checks the
setting as written, so the placement has to be named as well as the `card-headroom-mib` line (with only the headroom
line, the router's IQ8R logged the card headroom and left the R9700 at 15 GB). Test: [run.sh](benchmarks/radiance-headroom/run.sh),
the router's own yaml through `radiance-child.py`, prefix cache off, engine-bench with two runs:

| Preset | Setup | R9700 VRAM | Decode | Prefill at 30K | Decode at 30K deep |
|---|---|---:|---:|---:|---:|
| Qwen4 IQ6R | as served | 14.9 GB | 366.0 | 10,623 | 345.2 |
| | as served, placement named | 14.9 GB | 365.9 | 11,464 | 347.0 |
| | + card headroom | 18.2 GB | 365.7 | 11,432 | 325.4 |
| Qwen4 IQ8R | as served | 14.9 GB | 309.2 | 8,520 | 236.1 |
| | as served, placement named | 14.9 GB | 309.1 | 8,561 | 230.4 |
| | + card headroom | 21.1 GB | 314.8 | 8,643 | 258.3 |

The R9700 took all of its own expert halves (3.3 GB more on the IQ6R, 6.1 GB on the IQ8R), but the 9070 XT still reads
its halves of the same off-card experts from RAM, and every layer waits for it. Decode: no change on the IQ6R, +1.8% on
the IQ8R. The 30K-deep column is noisy (the model stopped at 98-256 tokens). Prefill moved within run-to-run noise.
Not adopted for the IQ6R. Adopted on 2026-12-19 for the two 128K IQ8R presets (`qwen4-35B-A3B-radiance-iq8r-128k` and
the huihui one, same shape): through the router the R9700 then holds 21.1 GB, and `throughput-test.py` read 405.6 against
401.6 tok/s (huihui 430.2 against 425.9), inside that test's ±30 spread. The 512K presets were not tested.

## Coding at effort high, 2026-12-23

The user had heard that NemoChonk is on par with Qwen4 and asked to test it: agent-eval's 8 hardest tasks, three times each, the router
preset as it was then, up to 32,768 tokens a reply. The requests named effort `high`, the model's own default; without that the preset gives `low`.

| | runs pass | time / run | tokens / run | ended the run itself |
|---|---:|---:|---:|---:|
| Qwen4-35B-A3B IQ6R | 24/24 | 1.3 min | 16.0K | 17/24 |
| **Mistral 5 Nano IQ8R** | **24/24** | 1.9 min | 11.5K | **24/24** |
| **the same on the faster setup** | **24/24** | **1.0 min** | **11.2K** | **24/24** |
| DeepSeek V4.1 1214, 1.83 bpw | 22/24 | 11.9 min | 27.2K | 21/24 |
| Cascade 3 IQ6R | 20/24 | 6.2 min | 52.3K | 2/24 |

- **On par is right, on this test.** Both models are at its ceiling, so it cannot say which is better.
- **It needs less work than Qwen4**: 21 turns a run against 33. It said "done" in every run and was right every time. On the setup of
  2026-12-19 it was still slower, taking 1.8 times as long per task (p = 0.002).
- **On the faster setup it is as fast as Qwen4**, and still passes 24 of 24: 1.0 min a run, 45% less time per task than before (p < 0.001), against Qwen4's 1.3. Task
  by task the two are level (p = 0.95, [compare-time.py](benchmarks/agent-eval/compare-time.py)). It ended every run itself, rightly each time, and wrote at 221 tok/s over all 24 runs
  (118 before). The same settings on the old model file passed 23 of 24 at 1.2 min: the one miss had a working fix at turn 35 of 50, kept polishing it and ran out of
  turns halfway through an edit. One miss in 24 is within luck (p = 1.0).
- **No overthinking here.** The longest of its replies was 5,935 tokens and the longest run took 5.8 minutes. [One published test](https://lowvramlab.com/notes/mistral-5-nano-8gb-vram)
  of a Q4 build, writing whole programs in one reply at `high`, hit its 24K limit on all 8 tasks. This is an 8-bit build working in short turns.
- **Ask for `high` when coding with it.** `low`, what the router gives by default, was not tested. In DeepSeek Harness, picking "high" sends `high` since
  2026-12-24 (it sent `max` before): [templates/dsh-cordis.patch.yml](templates/dsh-cordis.patch.yml).
- **It takes more of the PC**: 46 GiB of VRAM and 63 GiB of locked RAM, against Qwen4's 29 and 28 as the router runs them now.

Per task: [agent-eval.md](agent-eval.md). Scripts: [hook-think-high.sh](benchmarks/mistral5-nano/hook-think-high.sh),
[effort-probe.py](benchmarks/mistral5-nano/effort-probe.py). Run log: [run-mistral5-nano-think.log](benchmarks/agent-eval/run-mistral5-nano-think.log).

## Not done

- agent-eval at effort `low`, or on the other 13 tasks.
- Our patch was not sent upstream. It no longer needs to be: 2.13.0 takes an uneven `expert-split` for this model by itself.
