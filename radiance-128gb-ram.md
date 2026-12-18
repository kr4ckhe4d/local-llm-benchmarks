# Radiance router presets with 128 GB of RAM

Measured 2026-12-18, the day the PC went from ~30 GiB of usable RAM to 128 GB (123 GiB usable). Question:
which router settings were sized to save RAM, and what do they gain now that RAM is plentiful?

**Answer: two changes kept, one tried and dropped.**

1. **Every Radiance preset now keeps finished conversations in a 16 GiB pinned host tier** (`prefix-cache-mib: 16384`,
   was 0). A conversation that other prompts pushed out of VRAM comes back from RAM instead of being prefilled
   again: a ~100K-token conversation picked up again after three others starts in **1.5 s instead of 8.5 s on Qwen4,
   0.6 s instead of 15.7 s on Inkling**, and a 60K one in 8.7 s instead of 26.3 s on Qwen3.8-27B. Decode and
   prefill are unchanged on all five models checked.
2. **Qwen4 IQ6R has a 1M router preset** (`qwen4-35B-A3B-radiance-iq6r-1m`), and the huihui Qwen4 and Inkling
   have 512K presets ([below](#huihui-qwen4-and-inkling-at-512k)). The 1M preset's aliases are `qwen4-1m` and
   `qwen4-35b-a3b-1m`. On 2026-12-12 it loaded but left ~5.5 GiB of RAM free; it now locks ~36 GiB with the prefix tier, of 123.
   Needle recall 5/5 to 989K tokens. Up to 500K the 512K preset is faster; use 1M only beyond that.
3. **KV streaming** (Radiance's `kv-resident`: the KV cache in pinned RAM, a ring of it in VRAM) works on Qwen4 but
   lost at both 128K and 1M, so no preset uses it.

**RAM speed.** The new kit (2x64 GB, rated DDR5-6000 CL32) came up at the 4800 default, and every measurement in
this file was taken at 4800. EXPO at 6000 would not train at UCLK=MEMCLK; the PC now runs 5600 at 1:1, which
measures 50.4 GB/s on a triad against 43.5 at 4800 and 53.0 for the old 32 GB kit at 6000
([benchmarks/ram-bandwidth/](benchmarks/ram-bandwidth/results-20261218.md)). The presets that keep most experts on the
cards barely depend on it. Re-measured the same evening: no router preset moved beyond run-to-run noise at 5600, and
Strata IQ3_XXS gained about 3% (88.4 -> ~91.5 tok/s), [results](benchmarks/ram-bandwidth/results-20261218.md#the-models-at-5600-2026-12-18-evening).
The 512K and 1M presets' host pools went up 512 MiB a card the same evening, after a larger desktop footprint on the
RX 9070 XT left them ~90 MiB a card short.

Earlier the same day, before the RAM arrived, the two IQ8R presets stopped loading: the Plasma desktop held 1.18 GiB
of the RX 9070 XT, and the experts came up 50 MiB short of VRAM. Their host pool went from 11 to 12 GiB (commit
59c453e). The IQ6R presets have more VRAM to spare and loaded throughout.

## What was sized to save RAM

| setting | where | before | now |
|---|---|---|---|
| `prefix-cache-mib` | every Radiance yaml | 0 ("to keep locked RAM small") | 16384 |
| 1M context for Qwen4 | by hand only | 20 GiB locked of 30 | router preset |
| `checkpoint-dir` (Qwen4/Qwen3.8 linear-attention snapshots on the SSD) | Qwen4, Qwen3.8 | SSD | SSD (kept) |
| `ngram-placement: disk` (Qwen4's 19 GiB PLE table) | Qwen4 | NVMe | NVMe (kept) |
| `host-pool-mib` (experts in pinned RAM) | Qwen4 | smallest that starts | unchanged |

Kept as they were:

- **Checkpoints on the SSD.** Radiance's guide warns that a large pinned checkpoint store makes the kernel driver keep
  evicting the process's GPU queues, which stalls decode for tens of seconds. The SSD file has no such risk, and prefix
  hits already resume from it.
- **The n-gram table on the NVMe.** On 2026-12-10 the NVMe copy measured as fast as the table pinned in RAM
  ([radiance-qwen4.md](radiance-qwen4.md)); pinning 19 GiB more would buy nothing.
- **Host pools.** The pool holds whatever experts do not fit in VRAM. A larger pool moves *more* experts to RAM,
  which only adds KV room, and one person using one model already has room for two full 128K sessions. The smallest
  pool that starts stays the fastest.

## Prefix tier: a conversation coming back

[benchmarks/radiance-prefix/](benchmarks/radiance-prefix/): `prefix.py` sends, through the router, thinking off, 16
tokens each: three different wikitext prompts A, B, C of the same size (together more than the VRAM KV pool holds),
then A again with a new question (A', a conversation picked up again), then A once more (A''). `run.sh` sets
`prefix-cache-mib` in the preset's yaml, restarts the router and runs it. One run per point.

| model (preset) | prompt size | tier | A | A' | A'' | locked RAM |
|---|---|---|---|---|---|---|
| Qwen4-35B-A3B IQ6R, both cards (`-128k`) | ~104K | off | 9.16 s | 8.52 s (67,584 cached) | 2.99 s | 9.4 GiB |
| | | 16 GiB | 9.18 s | **1.48 s** (102,400 cached) | 0.32 s | 25.4 GiB |
| Qwen3.8-27B IQ8R, R9700 (`-128k`) | ~62K | off | 26.11 s | 26.27 s (none cached) | 14.26 s | 3.6 GiB |
| | | 16 GiB | 25.87 s | **8.69 s** (55,296 cached) | 3.96 s | 19.6 GiB |
| Inkling-2-Mini U6E, both cards (`-128k`) | ~102K | off | 15.55 s | 15.69 s (none cached) | 0.47 s | 8.2 GiB |
| | | 16 GiB | 15.59 s | **0.61 s** (100,352 cached) | 0.47 s | 24.2 GiB |

- Without the tier, A' is a full prefill on Qwen3.8 and Inkling. Qwen4 keeps part of A (its KV pool holds two
  full-length sessions) but still has to rebuild its linear-attention state from the last checkpoint.
- With it, the whole prompt is restored. Qwen3.8 still prefills the ~7K tokens after its last restorable checkpoint,
  hence 8.7 s rather than under a second.
- A'' (the same conversation again straight away) is faster with the tier on Qwen4 and Qwen3.8 too: the tier holds
  the newest prefix as well as the VRAM.
- Radiance logs the tier as "a finished conversation's KV is copied to host memory at once (16.00 GiB, ... 717,740
  tokens of context)" on Qwen4 at bf16, ~520K tokens on Qwen3.8 and Inkling.

Where it shows: pi, Claude Code and Open WebUI sessions that sit idle while another conversation, or a client's
side request (titles, tags), uses the KV cache. Agent harnesses that resend a long history every turn gain most.

### Does 16 GiB of pinned RAM cost speed?

`verify.sh` loads each preset through the router and runs `needle.py` (five facts in a wikitext prompt, then a
400-token summary; greedy) at ~8.7K and ~66K tokens, once with the tier and once without (`PCACHE=0`):

| preset | tier | decode ~8.7K | decode ~66K | prefill ~66K | recall |
|---|---|---|---|---|---|
| qwen4-35B-A3B-radiance-iq6r-128k | 16 GiB | 352.2 | 361.6 | 11,426 | 5/5 |
| | off (128k-base arm) | 352.7 | 362.4 | 11,577 | 5/5 |
| qwen4-35B-A3B-radiance-iq8r-128k | 16 GiB | 270.4 | 242.4 | 8,311 | 5/5 |
| | off | 260.8 | 239.4 | 8,047 | 5/5 |
| qwen3.8-27B-radiance-iq8r-128k | 16 GiB | 66.0 | 53.3 | 2,333 | 5/5 |
| | off | 66.0 | 53.6 | 2,341 | 5/5 |
| inkling-2-mini-radiance-u6e-128k | 16 GiB | 161.8 | 137.9 | 7,211 | 5/5 |
| | off | 161.7 | 138.0 | 7,230 | 5/5 |
| gemma4-12B-radiance-i8g-256k | 16 GiB | 152.1 | 112.5 | 5,158 | 5/5 |
| | off | 152.0 | 112.5 | 5,167 | 5/5 |

No difference beyond run-to-run noise. These are lower than the decode figures in each model's own write-up
because a greedy wikitext summary accepts fewer draft tokens than the code prompts used there. The other presets
loaded and answered with the tier too: 512K (356 / 350 tok/s), 1M (359 at 8.7K), huihui Qwen4 IQ8R (278 / 226),
huihui Qwen3.8 (68 / 51), huihui Inkling (177 / 130). Logs in
[benchmarks/radiance-prefix/verify-20261218/](benchmarks/radiance-prefix/verify-20261218/).

## 1M as a router preset

[radiance/qwen4-35B-A3B-iq6r-1m.yaml](radiance/qwen4-35B-A3B-iq6r-1m.yaml): the 512K preset's config (i8 KV, both
cards) with `max-model-len: 1048576` and `host-pool-mib: 17408`, the same as the 2026-12-12 by-hand run. Re-measured
with [benchmarks/radiance-long/](benchmarks/radiance-long/) `needle.py` (run-20261218-1m):

| prompt | prefill | decode at that depth | recall |
|---|---|---|---|
| 258,475 tokens | 24.3 s (10,649 tok/s) | 264.4 tok/s | 5/5 |
| 517,749 | 74.4 s (6,958) | 131.8 | 5/5 |
| 989,452 | 228.0 s (4,340) | 82.5 | 5/5 |

The same as on 2026-12-12 (23.5 s / 290, 69.4 s / 136, 228.5 s / 85 at ~1,000K). It locks ~20 GiB for the host pool,
embedding and vision encoder, plus the 16 GiB prefix tier; 81 GiB stayed available. The 512K preset decodes 271
tok/s at 500K against 132 here (its smaller KV pool leaves the experts more VRAM), so it stays the long-context
default up to 500K.

## Huihui Qwen4 and Inkling at 512K

Added the same day at the user's request: first 1M, then 512K ("maybe 512 is enough"), as the stock Qwen4 presets
showed 512K decoding about twice as fast as 1M at ~500K. Both 1M configs loaded and answered (huihui Qwen4 IQ8R: i8 KV,
24 GiB host pool, 43 GiB locked, 317 tok/s short; huihui Inkling: i8 KV, 12 GiB pool, 228 tok/s short) but are not
presets. Huihui Qwen3.8-27B is trained to 262K and, dense, holds only 128K on the R9700, so it has no long preset.

Measured through the router with `needle.py` (benchmarks/radiance-long/run-20261218-huihui-512k):

| preset | prompt | prefill | decode at that depth | recall |
|---|---|---|---|---|
| `huihui-qwen4-35B-A3B-abliterated-radiance-iq8r-512k` (i8 KV, 16 GiB pool) | 131,424 | 16.0 s | 196.6 | 5/5 |
| | 258,717 | 32.8 s | 191.0 | 5/5 |
| | 503,467 | 76.0 s | 141.7 | 5/5 |
| `huihui-inkling-2-mini-abliterated-radiance-u6e-512k` (bf16 KV, 11 GiB pool) | 131,607 | 21.8 s | 97.2 | 5/5 |
| | 495,703 | 178.7 s | 33.7 | 5/5 |
| same, i8 KV, 2 GiB pool (not kept) | 131,607 | 22.6 s | 102.9 | 5/5 |
| | 259,499 | 60.7 s | 78.4 | 5/5 |
| | 505,073 | 177.0 s | 59.0 | **2/5** |

- Huihui Qwen4 needed 16 GiB of host pool: 14 GiB was 0.64 GiB a card short. Its IQ8R experts are larger than the
  stock IQ6R's, so it decodes slower at depth than the stock 512K preset (142 vs 271 tok/s at ~500K).
- Inkling's i8 KV cache lost three of five facts at 505K, so the preset keeps bf16 and pays with an 11 GiB pool and a
  slow decode past ~250K. Its 128K preset stays the one for everyday use.

## KV streaming: tried, not used

Radiance 2.9.0 can keep a model's whole KV cache in pinned RAM and only a ring of it in VRAM (`kv-resident: N`,
docs/KV-STREAMING.md in the Radiance 2.9.0 source). Qwen4's sparse
attention reads at most ~2,048 selected tokens a step, so in principle the ring is enough and the VRAM it frees goes
to experts. `run.sh` gained a fifth ARMS field for it. Radiance raised the ring to 57,456 tokens (4 sequences x 7
rows x 513 blocks).

**128K** (run-20261218-128k, run-20261218-fit): with the cache in RAM the experts got 10.8 GiB of VRAM a card instead
of 8.6, the host pool could shrink from 6.5 to 2 GiB, and the KV backing went from 2 to 4 full-length sessions. Locked
RAM 15.9 GiB.

| prompt | prefill, KV in VRAM | prefill, streamed | decode, KV in VRAM | decode, streamed |
|---|---|---|---|---|
| 8,663 tokens | 0.9 s | 0.8 s | 352.7 | 338.2 |
| 65,831 | 5.7 s | 5.8 s | 362.4 | 294.7 |
| 120,357 | 10.8 s | 11.1 s | 343.6 | **244.6** |

Recall 5/5 on both. Decode at depth loses up to 29%: the ring misses cost more than the experts gain.

**1M** (run-20261218-1m): streaming does not free much VRAM at this length, because a 1M sequence still needs 5 GiB
of VRAM a card for the indexer keys and the prefill stage. The default 6.5 GiB host pool ran out of memory; at 15 GiB
it started and locked 62.5 GiB (the mirror alone is 22 GiB a rank for 4 x 1M).

| prompt | prefill, KV in VRAM | prefill, streamed | decode, KV in VRAM | decode, streamed |
|---|---|---|---|---|
| ~258K | 24.3 s | 40.9 s | 264.4 | 200.7 |
| ~518K | 74.4 s | 94.1 s | 131.8 | 115.8 |
| ~990K | 228.0 s | 225.3 s | 82.5 | 90.8 |

Only at ~990K is streaming slightly ahead on decode, while it is 40% slower to prefill 258K and locks three times the
RAM. Not worth a preset.

## Changes

- [radiance/](radiance/): `prefix-cache-mib: 16384` in all ten yamls; new `qwen4-35B-A3B-iq6r-1m.yaml`;
  `radiance-child.py` counts `prefix-cache-mib` in the RAM it waits for before starting a model.
- [models-preset.ini](models-preset.ini): the `qwen4-35B-A3B-radiance-iq6r-1m` preset.
- [benchmarks/radiance-long/run.sh](benchmarks/radiance-long/run.sh): optional `kv-resident`, `prefix-cache-mib` and
  extra model keys per arm.
- [benchmarks/radiance-prefix/](benchmarks/radiance-prefix/): `prefix.py`, `run.sh`, `verify.sh` and their results.
- [benchmarks/ram-bandwidth/](benchmarks/ram-bandwidth/): `triad.c` and the 4800 vs 5600 bandwidth results.
