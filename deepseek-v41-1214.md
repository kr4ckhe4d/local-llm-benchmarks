# DeepSeek V4.1 Flash 1214 at 1.83 bits on two cards and 98 GB of RAM (2026-12-23)

A 552B-parameter MoE (384 routed experts a layer, 6 active, plus a 197B lookup table) running on this PC: RX 9070 XT (16 GB),
R9700 (32 GB), 128 GB of DDR5. The build is Pearcenator's V2, about 1.83 bits a weight, in Radiance's `.rad` format.

**Summary.** It runs well, but Qwen4 35B-A3B is as good a coding agent on this PC and far faster:

- **Agent coding: 53/63 against Qwen4's 50/63.** Three runs is inside this eval's noise (Fisher p = 0.65). No false claims.
- **With thinking on it solves 22 of 24 runs on the 8 hardest tasks, against 14 with it off. Qwen4 with thinking on solves all 24,
  9 times faster**, so DeepSeek is not worth its size here for coding.
- **Speed: ~43 tok/s, and it holds with depth** (36 tok/s after a 248K prompt). Qwen4 on Radiance decodes ~366.
- **Recall 5/5** at 31K, 120K and 248K tokens.
- **Cost:** 98 GiB of locked RAM, both cards full, 236 GiB of disk, about twice Qwen4's time per agent task.

It was never on the router. Not tested: images.

**The model files were deleted on 2026-12-23**, once Qwen4 had done the same work nine times faster. This exact build is
`Pearcenator/DeepSeek-V4.1-Flash-1214-IQR-V4-1.83bpw-RAD` on Hugging Face, revision `5c241448`, a 253.6 GB download.

> **The first 40 agent runs and all the speed tests at DDR5-5600 were done on RAM that turned out to be unstable.** The PC
> crashed during run 41; see [The memory fault](#the-memory-fault). The last 23 runs are at DDR5-4800, which tested clean.

## Setup

- **Weights:** `deepseek-v4.1-flash-1214-tp4-phaseb-b5-mxfp4.rad`, 253.6 GB, SHA-256 checked after the download. About 123 GiB is
  the expert plane; the file also holds the lookup table (read from the NVMe) and the DSpark drafter.
- **Engine:** the author's fork, `RadianceTP4-Lab` at `bf947001` (Radiance 2.12.0), built here: 231 of 231 host tests passed.
- **Config:** `tp: 2`, `placement: expert_tiered`, `expert-split: "144,240"` (experts on the 9070 XT, R9700), 96 GiB host pool,
  fp8 KV, 256K window, DSpark up to 5 tokens. It loads in 27-30 s and leaves ~20 GiB of RAM free.
- **Author's quality figure, not confirmed here:** KLD 0.0116, 94.7% same top token. The reference is a file they call "native
  E4M3" whose origin they do not explain.

Script: [split-test.sh](benchmarks/deepseek-v41-1214/split-test.sh). A watchdog kills the container below 5 GiB of free RAM; it never fired.

## Splitting the experts between the cards

64K window, DDR5-5600, one run each, so 1-3 tok/s is noise.

| Experts, 9070 XT / R9700 | Decode | Code only | Prefill at ~29K |
|---|---:|---:|---:|
| 96 / 288 | 41.5 | 55.8 | 994 |
| 128 / 256 | **44.2** | **59.1** | 1,286 |
| 160 / 224 | 41.4 | 55.7 | 1,471 |
| 160 / 224, 98 GiB pool | 42.9 | 55.2 | 1,558 |
| 176 / 208 | 39.9 | 49.3 | **1,743** |
| 192 / 192 | 38.0 | 44.6 | 1,692 |
| **144 / 240, 256K window (used below)** | 43.4 | 54.9 | 1,606 |

Decode changes little. Prefill gains from a more even split.

At DDR5-4800 the 144 / 240 setup decodes the same, 42.8 tok/s. Its one cold prefill read 964 tok/s against 1,606, but the agent
runs at 4800 read 29K prompts at ~2,750, so that single figure says little about the RAM speed.

## Long context

`needle.py`, five facts at 5-95% depth, thinking off, DDR5-5600:

| Prompt tokens | Prefill | Recall | Decode afterwards |
|---:|---:|---:|---:|
| 31,252 | 1,845 tok/s | 5/5 | 33.2 tok/s |
| 120,485 | 1,771 tok/s | 5/5 | 37.2 tok/s |
| 248,340 | 1,828 tok/s | 5/5 | 36.0 tok/s |

A full 248K prompt still takes 136 s to read.

## Set `checkpoint-interval`, or every agent turn starts from zero

The author's configs use `checkpoint-interval: 65536`. A follow-up turn can only resume from a checkpoint, so any conversation
under 64K tokens was read again from the start on every turn. A checkpoint is 6.8 MiB a card, so 4096 costs next to nothing:

| Prompt tokens | Turns, 65536 / 4096 | Wait for first token | Whole turn |
|---|---:|---:|---:|
| 5-15K | 19 / 212 | 4.5 → **1.2 s** | 6.6 → **4.4 s** |
| 15-25K | 27 / 222 | 7.4 → **1.1 s** | 11.0 → **5.0 s** |
| 25-40K | 39 / 113 | 10.2 → **1.2 s** | 13.4 → **5.4 s** |

Medians over agent-eval turns, DDR5-4800. Answers do not change: the same 36 scripted prompts, greedy, gave 36 identical replies
with resuming on and off ([cache-ab.py](benchmarks/deepseek-v41-1214/cache-ab.py)). In a separate check the model once said it
could not find a code it had been given ~11K tokens earlier; it did so with resuming off too, so that is the model.

## Coding

**agent-eval** (21 tasks x 3, thinking off, temperature 1.0, top-p 0.95, top-k 20; the settings of the Qwen4 row in
[agent-eval.md](agent-eval.md)):

| | DeepSeek 1214, 1.83 bpw | Qwen4 35B-A3B Q6 (llama.cpp) |
|---|---:|---:|
| Runs passed | **53/63 (84%)** | 50/63 (79%) |
| Tasks passed all 3 runs | 15/21 | 13/21 |
| Synthetic / real repos | 29/30 / 24/33 | 29/30 / 21/33 |
| False claims | 0 | 0 |
| Correct when it says "done" | 40/40 | 38/38 |
| Hit the turn limit | 21 | 25 |
| Time per run, the last 22 (resuming on) | 197 s | 93 s |
| Passes in those 22 | 17 | 19 |

- **Better:** `tomlkit-multiline-comment` 3/3 against 1/3, `markdown-uneven-backticks` 2/3 against 1/3, `click-func-type-message`
  3/3 against 2/3.
- **Worse:** `sqlparse-begin-end-split` 1/3 against 2/3. Neither solves `tomlkit-sort-keys` with thinking off.
- The average over all 63 runs is 281 s, but the first 41 re-read the conversation every turn, so it is not a fair figure.
- 35 of the first 40 runs passed, and 18 of the 23 at DDR5-4800. The 23 are mostly a third pass plus the hard tomlkit tasks.
  Qwen4 also did better on the early ones (31 of 40, then 19 of 23), so this does not show that the unstable RAM changed scores.

**The five early failures, tried again on stable RAM: 1 of 5 passes.** Each run that failed among the first 40 got one new try at
DDR5-4800. `slow-dedupe` passed; `markdown-uneven-backticks`, `tomlkit-inline-table-delete`, `tomlkit-sort-keys` and
`sqlparse-begin-end-split` ran out of turns. The 53/63 does not change, since rerunning only failures can only raise a score.

One thing did differ. Three of the first 40 runs fell into repetition (6 replies of the same text up to the 12,288-token limit) and
all three failed. None of the 28 runs on stable RAM did, nor any of Qwen4's 63. That may be the bad RAM, but three cases do not
prove it, and heavily compressed models can loop by themselves. Reruns:
[`results/pilot-deepseek-v41-rerun-failed/`](benchmarks/agent-eval/results/pilot-deepseek-v41-rerun-failed/summary.txt).

**One-shot code** (`code-quality-test.py`, one draw, thinking off): 44/50 checks, 5 of 7 tasks clean. It lost 4 checks on `textwrap`
and 2 on `urljoin`. Qwen4 Q6 has 36/50 on the same test.

## Thinking on: the 8 hardest tasks

The 8 agent-eval tasks that DeepSeek or Qwen4 failed at least once with thinking off, three runs each, thinking on at the
template's default effort (75, its "high"), up to 32,768 tokens a reply, the reasoning sent back every turn. All at DDR5-4800.

| Task | Thinking off | Thinking on | Qwen4, thinking on | Minutes a run, off → on | Qwen4 on |
|---|---:|---:|---:|---:|---:|
| `markdown-uneven-backticks` | 2/3 | **3/3** | 3/3 | 4.3 → 6.9 | 0.6 |
| `slow-dedupe` | 2/3 | **3/3** | 3/3 | 7.6 → 14.7 | 2.3 |
| `click-func-type-message` | 3/3 | 3/3 | 3/3 | 4.2 → 3.6 | 1.0 |
| `click-default-map-nargs` | 2/3 | **3/3** | 3/3 | 3.7 → 5.6 | 2.0 |
| `sqlparse-begin-end-split` | 1/3 | **3/3** | 3/3 | 10.0 → 18.6 | 0.8 |
| `tomlkit-inline-table-delete` | 1/3 | **3/3** | 3/3 | 5.5 → 19.5 | 2.0 |
| `tomlkit-multiline-comment` | 3/3 | 3/3 | 3/3 | 3.2 → 5.7 | 0.3 |
| `tomlkit-sort-keys` | 0/3 | **1/3** | 3/3 | 4.5 → 20.5 | 1.4 |
| **Total** | **14/24** | **22/24** | **24/24** | 5.4 → 11.9 | 1.3 |

- **Qwen4 35B-A3B does the same tasks at least as well, 9 times faster.** It solved all 24, in 31 minutes against 4.7 hours
  ([agent-eval.md](agent-eval.md)). The gap in passes could be chance (p = 0.49); the gap in time is not. So for coding on this PC
  there is no reason to run DeepSeek instead.
- **Thinking is a real gain for DeepSeek** (Fisher p = 0.02), if a little flattered: the tasks were picked because a model had failed
  them with thinking off, so a fresh run with it off would probably score a bit better than 14.
- **It finishes.** 3 of 24 runs used all 50 turns, against 17 with thinking off. It said "done" 21 times and was right every time.
- **Only `tomlkit-sort-keys` still fails**, out of turns all three times. The one pass had the fix in place when the turns ran out.
- **Cost:** 2.2 times as long and twice the tokens (27.2K a run against 13.5K). 77% of what it writes is thinking.
- No repetition loops in 747 replies, and no kernel errors in almost five hours.
- **One run is a replacement.** In one `markdown-uneven-backticks` run the model found the PC's own newer python-markdown, with the fix in
  it, and copied it. The sandbox now hides those packages, and the run was made again.
- The "off" minutes are from the runs with resuming on (one a task, two for `sort-keys`).

Results: [`results/deepseek-v41-1214-rad-think/`](benchmarks/agent-eval/results/deepseek-v41-1214-rad-think/summary.txt).

## Where the time goes

Two one-minute samples of the server's counters during the thinking-on run, fitted to the time per step (R² 0.99-1.00,
[speed-profile/](benchmarks/deepseek-v41-1214/speed-profile/)). A step takes ~50 ms and yields ~2.1 tokens:

| Part of a step | Time |
|---|---:|
| 9070 XT fetching 0.71 GB of experts from RAM | 25 ms |
| R9700 fetching 0.53 GB of experts from RAM | 8 ms |
| Everything else, mostly compute | 17 ms |

- **The 9070 XT's PCIe link is the limit:** ~28 GB/s, about all that 5.0 x8 carries. It finds 63% of the experts it needs in its own
  memory, the R9700 86%. Faster RAM would not help: 43.4 tok/s at DDR5-5600, 42.8 at 4800.
- **Estimated from the fit, not tested:** splitting the experts 128 / 256 +3-6%, less spare VRAM +2%, the monitor on the
  motherboard's output +3%, most of the drafter's experts on the R9700 +5% (needs a patch: the drafter always splits evenly). They
  overlap; together about +10%, 42 to 46 tok/s.
- **Thinking less saves more:** halving it would cut the time per task by about a third.

## The memory fault

At 04:41 on 2026-12-23, during run 41, the kernel panicked ("Attempted to kill init"). It was not out of memory. A kernel pointer had
one bit flipped. After the reboot a 96 GiB pattern test found wrong bits in the same byte position on its 11th and 12th passes.

| RAM setting | Test | Result |
|---|---|---|
| DDR5-5600, EXPO timings, FCLK 2067 | 96 GiB, 97 s, 12 passes | wrong words in passes 11 and 12 |
| DDR5-4800, 1.10 V, FCLK Auto | 100 GiB, 30 min, 153 passes | clean |

This points to the faster settings, not proven: ~23 GiB could not be tested and MemTest86+ was not run. The PC stays at 4800. At
4800 it then ran 97.8 GiB of locked experts for over an hour without an error in the log. Test:
[memtest.c](benchmarks/ram-bandwidth/memtest.c).

## Not tried

ISTA-DASLab published GSQ-RCO GGUFs of the same model on 2026-12-22. Their card puts the 1.75-bit build level with the original
(94.0 against 93.8, the average of three benchmarks at reasoning effort 50). With its lookup table and drafter it needs ~224 GiB
of disk. It is about the same size as this build, so it would be about as slow here.
