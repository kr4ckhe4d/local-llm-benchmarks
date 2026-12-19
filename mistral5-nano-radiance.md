# Mistral 5 Nano on Radiance, with the experts split unevenly across the two cards (2026-12-19)

Radiance has no Mistral 5 Nano support in a release yet. PR #1394 on Codeberg (`mistrallarge5`, by hazyumps) ports
it, and the maintainer is merging it by hand. This page builds that port with one change of ours and measures it on
this PC's two cards: the RX 9070 XT (16 GB) and the R9700 (32 GB).

**Summary.** Radiance plans one VRAM split for both cards from the smaller one, so with the port's even split of
experts the R9700 used only 15 of its 32 GB. Two changes fix that:

- **Per-card headroom.** Setting `memory: {card-headroom-mib: {0: 512}}` turns on a Radiance feature (since 2.3.0)
  that lets the bigger card fill the room above the smaller card's with resident experts. It needs `placement: expert_tiered`.
- **An uneven expert split.** Our patch lets the port take `expert-split` (already in Radiance for DeepSeek V4.1,
  ERNIE and GLM). `"160,352"` puts 160 of the 512 experts on the 9070 XT and 352 on the R9700.

Together they take decode from 98.8 to **121 tok/s** and prefill at 30K from 3,003 to **5,550 tok/s**, at no
measurable quality cost (KLD against llama.cpp's Q8 0.0037 against 0.0035 for the even split, same top-1). For
comparison, llama.cpp's Q8 on the router decodes 31.5 tok/s and prefills ~690 (see [mistral5-nano.md](mistral5-nano.md)).
It is on the router as `mistral5-nano-radiance-iq8r-128k`, with the short names (see Router preset).

## Build

- **Source:** hazyumps' branch `mistrallarge5` at `8883f39b` (on Radiance 2.10.1), plus two local commits on the fork
  branch `mistral5-expert-split` in `~/code/radiance` (worktree `~/code/radiance-m5`; pushed to kr4ckhe4d/radiance on GitHub):
  - `934cb9dd` `mistrallarge5: honour expert-split`: `NemoChonkMoe::expert_window` takes the setting and calls
    `rad_expert_split` (even counts, as the MoE GEMM's two parity tables need) instead of always dividing 512 by the
    card count. The shared MoE block it feeds already handles uneven runs (GLM uses it).
  - `80d85ae1`: the port's unit test calls the new signature, and checks uneven splits (`160,352`, three ranks) and
    refusals (a list that does not sum to 512, an odd count).
- **Image:** `docker/build.sh -t gfx1201` gives `radiance:80d85ae191e2`. All 221 host tests passed. The build fetches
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

`mistral5-nano-radiance-iq8r-128k` (aliases `mistral5-nano`, `mistral-5-nano`, `nemochonk-nano`, moved from the llama.cpp
preset), config [radiance/mistral5-nano-iq8r.yaml](radiance/mistral5-nano-iq8r.yaml): the 160/352 setup above with a 48 GiB
host pool, an 8 GiB prefix cache and MTP 2. `radiance-child.py` now reads a top-level `router-image:` line, so this preset
runs the fork image while the others stay on the 2.9.0 release. Through the router
([results](benchmarks/mistral5-nano/radiance/router/)):

- **Speed:** 123.9 tok/s decode (MTP accepting 55%), 105.6 tok/s at 32K deep (llama.cpp: 31.5 and 30.0). Loads in ~16 s.
  The 32K run's prefill number is not usable: Radiance's prefix cache kept all but 1,078 tokens of the prompt from the
  script's warm-up (the script's cache-off flag is llama.cpp's); the cold 30K prefill above (5,550 tok/s) stands.
- **Vision and tools:** read the probe image right (`PROBE-770487`, the three shapes, 7 + 35 = 42) and made two parallel
  `get_weather` calls, then answered from the results.
- **Effort:** Mistral 5 has no thinking-off level; `low` is its least. A request naming no effort gets `low`
  (`chat-template-kwargs`), and `none` / `minimal` render `low` too (the port's rule); `medium` maps to `high`, `xhigh` to
  `max`. On a two-part puzzle: no effort, `none` and `low` 74 reasoning tokens, `high` 219, `max` 300, all right.
  `thinking-check.py` therefore marks the three "thinking off" rows (no field, `none`, Anthropic without thinking) as
  thinking (~66 characters); on llama.cpp the router's zero thinking budget cuts the thinking off instead.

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

## Not done

- Not tested past 128K, and nothing at 2-4 streams.
- The patch is not sent upstream. It would belong with the #1394 merge.
