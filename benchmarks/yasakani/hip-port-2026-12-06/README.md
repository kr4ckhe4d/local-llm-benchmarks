# YASAKANI Qwen4 HIP port: decode speed-up and depth, 2026-12-06

Engine: YASAKANI 0.6.5 Qwen4 engine ported to HIP (gfx1201), branch `hip-qwen4` of
https://github.com/kr4ckhe4d/yasakani (commit afd64e0). GPU: Radeon AI PRO R9700, `--ple-mode mmap`,
model `qwen4-35b-a3b-max-quality-32gb-v2.yskn` (17.9 GiB), DFlash2 drafter for "draft on".

| File | What |
|---|---|
| `bench4-on.json`, `bench4-off.json` | `yasakani bench`, 4 built-in prompts x 2 runs, 512 tokens: mean 187.1 tok/s draft on, 126.2 off (168 / 103.5 before this round) |
| `before-bd-*.json`, `after-bd-*.json` | real-code prompts (llama.cpp source) of 12,648 / 51,835 / 97,645 tokens, 256 tokens out, 1 run, draft on/off, before and after the decode work |
| `depth-real-after.txt` | summary of the `after-bd` runs |
| `depth-m1-clean.txt` | `qwen4_cli --bench` synthetic sweep to 200K before the decode work: 8.77 ms/tok at 512, 11.23 at 200K; prefill 1,482-1,642 tok/s to 64K, 889 at 200K |
| `ktrace-m1.txt` | per-kernel GPU time of one decode step before the work (roctracer LD_PRELOAD tracer) |

Decode with real prompts, tok/s (before -> after):

| Context | Prefill | Draft off | Draft on |
|---|---|---|---|
| 12.6K | 950 | 97.3 -> 119.0 | 126.9 -> 155.7 |
| 51.8K | 840 | 97.6 -> 111.1 | 141.9 -> 149.6 |
| 97.6K | 804 | 91.0 -> 103.8 | 176.1 -> 153.4 |

Draft-on numbers move with draft acceptance (3.2-4.2 tokens per pass here, n=1), so the 97.6K drop is noise from
acceptance, not the kernels. llama.cpp Qwen4 UD-Q6_K_XL + MTP for comparison ([qwen4-35B-A3B.md](../../../qwen4-35B-A3B.md)):
61 tok/s and 2,242 tok/s prefill at 124K. Quality of the 18 GB YASAKANI build against Q6 is not measured yet.
