# One 256K preset per model (2026-12-19)

**Since 2026-12-31 the three Qwen4 presets have a 512K window again** ([below](#qwen4-back-to-512k-2026-12-31)); the others stay at 256K.

The user asked for every router preset to keep only a 256K window ("for all presets only keep 256 context"), one preset
per model. Before this, most presets were 128K, with 512K and 1M variants of Qwen4 IQ6R and 512K variants of the huihui
Qwen4 and Inkling. Each model now has one `-256k` preset with a 262,144-token window. The 128K, 512K and 1M preset
names (and their aliases) are aliases of it in `models-preset.ini` and in each Radiance yaml's `aliases:`.

| Preset | Was | Changed |
|---|---|---|
| `qwen4-35B-A3B-radiance-iq6r-256k` (default) | `-128k`, `-512k`, `-1m` | host pool 6.5 -> 9.5 GiB, bf16 KV kept |
| `qwen4-35B-A3B-radiance-iq8r-256k` (since 2026-12-31 with a quicker setup: [radiance-qwen4.md](radiance-qwen4.md#8-bit-faster-344-toks-on-coding-turns-up-from-229-2026-12-31)) | `-128k` | host pool 12 -> 16 GiB |
| `huihui-qwen4-35B-A3B-abliterated-radiance-iq8r-256k` (since 2026-12-25 a faster 6-bit one, `huihui-qwen4-35B-A3B-abliterated-radiance-iq6r-256k`: [huihui-qwen4-inkling.md](huihui-qwen4-inkling.md); this name is its alias) | `-128k`, `-512k` | host pool 12 -> 16 GiB |
| `inkling-2-mini-radiance-u6e-256k` | `-128k` | host pool 0 -> 4 GiB |
| `huihui-inkling-2-mini-abliterated-radiance-u6e-256k` | `-128k`, `-512k` | host pool 0 -> 4 GiB |
| `mistral5-nano-radiance-iq8r-256k` | `-128k` | window only (its 48 GiB pool already covered it) |
| `gemma4-12B-radiance-i8g-256k` (removed 2026-12-31) | (already 256K) | none |
| `bonsai2.5-27B-ternary-vision-256k` (llama.cpp) | `-128k` | `ctx-size 262144` |

Every preset keeps bf16 KV. The 512K/1M presets used i8 KV, and i8 cost the huihui Inkling recall at 505K
([radiance-128gb-ram.md](radiance-128gb-ram.md)). Radiance sizes the cache for 1.0-1.6 full-length 256K sessions at once
on these settings, which is enough for one person.

## Recall and speed at ~246K tokens

[benchmarks/radiance-256k/run.sh](benchmarks/radiance-256k/run.sh) loads each preset through the router and runs
[needle.py](benchmarks/radiance-long/needle.py) once at ~250K target: a wikitext prompt with five facts planted at
5-95% depth (recall), then the same prompt asking for a summary (decode at that depth). Results in
[benchmarks/radiance-256k/run-20261219-1817/](benchmarks/radiance-256k/run-20261219-1817/).

| Preset | Prompt | Recall | Prefill | Decode at depth | R9700 / 9070 XT VRAM | Locked RAM |
|---|---:|---|---:|---:|---|---:|
| Qwen4 IQ6R | 246,404 | 5/5 | 10,623 tok/s (23 s) | 293 tok/s | 15.0 / 15.6 GB | 28.4 GiB |
| Qwen4 IQ8R | 246,404 | 5/5 | 7,067 tok/s (35 s) | 185 tok/s | 23.2 / 15.6 GB | 34.9 GiB |
| huihui Qwen4 IQ8R | 246,404 | 5/5 | 7,109 tok/s (35 s) | 170 tok/s | 23.2 / 15.6 GB | 34.9 GiB |
| Inkling | 247,502 | 5/5 | 4,675 tok/s (53 s) | 76 tok/s | 14.7 / 15.3 GB | 28.9 GiB |
| huihui Inkling | 247,502 | 5/5 | 4,675 tok/s (53 s) | 77 tok/s | 14.7 / 15.3 GB | 28.9 GiB |
| Mistral 5 Nano | 248,341 | 5/5 (see below) | 4,103 tok/s (61 s) | 134 tok/s | 32.0 / 15.7 GB | 63.4 GiB |
| Gemma 4 12B | 244,400 | 5/5 | 2,368 tok/s (103 s) | 63 tok/s | 14.6 / 15.2 GB | 30.9 GiB |
| Bonsai 2.5 27B (llama.cpp) | 246,578 | 5/5 | 549 tok/s (449 s) | 24 tok/s | 16.1 / 9.2 GB | 0 |

Locked RAM includes the 16 GiB pinned prefix tier the Radiance presets carry (8 GiB on Mistral).

Mistral first scored 4/5: it cannot turn thinking off (its lowest effort is `low`), so it spent needle.py's 200-token
answer budget listing the facts and was cut off before the fifth. needle.py now takes `--recall-tokens`; with 1,500 it
answered all five (`mistral5-nano-radiance-iq8r-256k-recall1500.json`).

## Short-prompt decode

`throughput-test.py` through the router, 2 runs, 700 tokens
(`benchmarks/radiance-256k/run-20261219-1817/throughput-*.txt`):

| Preset | 256K | 128K, same test |
|---|---:|---:|
| Qwen4 IQ6R | 458.8 tok/s | not measured this way |
| Qwen4 IQ8R | 404.7 | 405.6 (2026-12-19, with card headroom) |
| huihui Qwen4 IQ8R | 429.9 | 430.2 |
| Inkling | 199.2 | not measured this way |
| huihui Inkling | 230.1 | not measured this way |
| Mistral 5 Nano | 121.6 | 123.9 |
| Bonsai 2.5 27B | 81.3 | 79.3 (2026-12-15) |

Where a 128K figure from the same test exists, the 256K preset is within the run-to-run spread: the larger cache did not
cost short-prompt decode. Engine-bench decode figures in the README (366 tok/s for the IQ6R and so on) are from the 128K
configs and a different test.

## What was dropped

The 512K and 1M windows. For prompts past 256K the old measurements stay as the record:
[radiance-qwen4-long.md](radiance-qwen4-long.md) (IQ6R 5/5 to 989K) and [radiance-128gb-ram.md](radiance-128gb-ram.md)
(huihui presets at 512K). Their configs are in git history.

## Qwen4 back to 512K (2026-12-31)

The user asked whether every preset could go to 512K, and chose the three Qwen4s. They are `-512k` now (`qwen4-35B-A3B-radiance-iq6r-512k`, the default, `qwen4-35B-A3B-radiance-iq8r-512k` and
`huihui-qwen4-35B-A3B-abliterated-radiance-iq6r-512k`); the `-256k` names and all older ones are aliases. Two settings changed: `max-model-len: 524288`, and `kv-cache-dtype: i8` in the place of bf16 to make the
room. The host pools stay as they were, and so does the locked RAM (36, 43 and 37 GiB). The cache holds 1.1 full-length conversations, against 1.4 at 256K on the default, so two long ones at once push each other out.

| | Qwen4 IQ6R | Qwen4 IQ8R | huihui Qwen4 IQ6R |
|---|---:|---:|---:|
| Facts found in 246K / 493K tokens | 5/5, 5/5 | 5/5, 5/5 | 5/5, 5/5 |
| Reading a new prompt of 246K / 493K tokens | 25 / 55 s | 45 / 96 s | 28 / 62 s |
| Writing at 246K / 493K tokens | 321 / 255 tok/s | 266 / 183 tok/s | 362 / 243 tok/s |
| KLD against BF16, 512K (256K before) | 0.0283 (0.0284) | 0.0264 (0.0263) | 0.0309 (0.0304) |
| Writing, saved coding turns, 512K (256K) | 405 tok/s (407) | 360 (353) | 386 (401) |
| ... difference, 95% interval | -5 to +4% | -3 to +7% | -9 to +1% |
| First token of a follow-up, 512K (256K) | 0.15 s (0.15) | 0.31 s (0.29) | 0.16 s (0.16) |
| First token of a new conversation, average, 512K (256K) | 2.2 s (2.1) | **4.6 s (3.4)** | 2.6 s (2.3) |

What it costs: the IQ8R reads a new coding conversation about 30% slower (5.8K tok/s against 8.4K at ~20K tokens), the huihui one about 13% slower. On the default no cost was measured beyond the spread between runs.

**How it was measured:** [benchmarks/qwen4-512k/](benchmarks/qwen4-512k/) (run.sh, chain.sh), each preset started the way the router starts it, the 256K ones on the same day (the IQ8R's that morning). 192 replies a setup for the
coding turns. The needle runs are one each.

**Checks:** image, parallel tool calls and every thinking level work on all three. The odds while writing with drafts against reading the same text back: KLD 0.027 +/- 0.002 on the default, where the 256K preset gives
0.025 +/- 0.002 in the same test; 0.023 on both others, as at 256K. Mixed traffic, 10 minutes on the default and 5 on each other: 977 requests, no error, no freeze.

**Not tested:** coding tasks at these lengths, and more than one conversation past 256K at once. Bonsai 2.5 is trained to 256K, so it stays there (so was Gemma 4, removed the same day). Inkling, Cascade, Mistral and Glimmer are built for 1M and could be
moved; Inkling writes only ~34 tok/s at 496K and needs the bf16 cache there ([radiance-128gb-ram.md](radiance-128gb-ram.md)).

## Qwen4 at 1M (2027-01-01)

The user asked to test a 1M window as well. It works on the default Qwen4 (IQ6R), and short conversations write almost as fast as with 512K. It is a test only: **the router still serves 512K.** Two settings differ from the preset:
`max-model-len: 1048576` and `host-pool-mib: 17408` (9728 on the router). 16384 is 0.32 GiB a card too small and stops at startup. It locks 44 GiB of RAM (36 at 512K) and leaves 70 GiB free.

| Qwen4 IQ6R | 1M window | 512K window (router) |
|---|---:|---:|
| Facts found in 246K / 493K / 742K / 1,000K tokens | 5/5, 5/5, 5/5, 5/5 | 5/5, 5/5, -, - |
| Reading a new prompt of 246K tokens | 29 s | 25 s |
| ... 493K | **90 s** | **55 s** |
| ... 742K | 143 s | - |
| ... 1,000K | 213 s | - |
| Writing at 246K / 493K tokens | 303 / 225 tok/s | 321 / 255 tok/s |
| Writing at 742K / 1,000K tokens | 134 / 91 tok/s | - |
| First token of a second question on the same text, 1,000K | 0.7 s | - |
| KLD against BF16 | 0.0283 | 0.0283 |
| Writing, saved coding turns | 399 tok/s | 405 tok/s |
| First token of a follow-up | 0.17 s | 0.15 s |
| First token of a new conversation, average | 2.6 s | 2.2 s |
| Locked RAM | 44 GiB | 36 GiB |

On the coding turns both setups wrote the same number of tokens in every set, and the 1M one was 1.4% slower (95% interval 1 to 2%). A new prompt reads about 18% slower (10.4K tok/s against 12.7K at ~20K tokens).
The difference grows with length because the conversation takes card memory from the model: Radiance lends the unused part of the cache to the experts, up to 6.4 GiB a card, and takes it back as the conversation fills it.
The cache holds one full 1M conversation, so a second long one pushes the first out of the cards (to the 16 GiB tier in RAM).

Against the 1M preset of 2026-12-18 on Radiance 2.9.0 ([radiance-128gb-ram.md](radiance-128gb-ram.md)) the long end is slightly faster: 1,000K tokens read in 213 s (989K in 228 s then) and written after at 91 tok/s (83 then).

**Checks:** image, parallel tool calls and every thinking level work. The odds while writing with drafts against reading the same text back: KLD 0.025 +/- 0.002, as at 512K. Mixed traffic for 5 minutes: 228 requests, no error, no freeze.

**How it was measured:** [benchmarks/qwen4-1m/](benchmarks/qwen4-1m/) (run.sh, chain.sh), the same scripts as for 512K; the 512K figures are of the day before. The long prompts are one run each.

**Not tested:** reasoning over text this long (planted facts are the easy case), coding at these lengths, coming back to a 1M conversation that was pushed out, and the 8-bit and the uncensored Qwen4 at 1M.
