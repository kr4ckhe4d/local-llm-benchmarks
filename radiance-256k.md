# One 256K preset per model (2026-12-19)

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
| `gemma4-12B-radiance-i8g-256k` | (already 256K) | none |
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
