# YASAKANI on the R9700: Qwen4 ported to HIP, 187 tok/s greedy, level with llama.cpp's Q6 on agent-eval when sampled

Measured 2026-12-05 and 2026-12-06 on the Radeon AI PRO R9700 alone (YASAKANI uses one card; `--device 1`), ROCm
7.2.4. YASAKANI 0.6.5 from [yasakani-dev/yasakani](https://github.com/yasakani-dev/yasakani). Its Qwen4 engine is
CUDA-only upstream, so it was ported to HIP here: branch `hip-qwen4` of
[kr4ckhe4d/yasakani](https://github.com/kr4ckhe4d/yasakani/tree/hip-qwen4). Raw output in
[`benchmarks/yasakani/`](benchmarks/yasakani/).

**Verdict: faster than llama.cpp and as good, if the client sends sampling settings.** YASAKANI's own weights
(17.9 GiB, against 26 GB for Unsloth's Q6) scored **51/63 on agent-eval at temperature 1.0, against 50/63 for
llama.cpp UD-Q6_K_XL**, with one false "done" claim against none. But YASAKANI serves Qwen4 **greedy unless the request
says otherwise**, and greedy it falls into loops: 34/63. Its drafter only runs greedy, so the speeds split in two:
**187 tok/s greedy with DFlash2** (2.0x llama.cpp) and **126 tok/s sampled** (1.36x). Prompt reading is 2.5-4x
slower than llama.cpp's. Inkling-2 Mini runs too, from a second port: output identical to the RTX 5090 reference and
93 tok/s, against 54-62 on llama.cpp and 68 on Strata.

---

## What YASAKANI is

An inference engine written for two models on one RTX 5090 (Qwen3.8-27B and Qwen4-35B-A3B, plus experimental
Inkling-2 Mini and Gemma 4 31B), with an OpenAI-compatible server and a browser UI. It does not read GGUF. Its weights
are its own `.yskn` files, converted by the project from the BF16 release with calibration text (English, Japanese,
code, maths):

* **MoE experts and most matrices:** "LNORD", a codebook format (8-bit indices into per-layer tables; K=8 in the
  kernels for the max-quality tier).
* **Dense trunk, hyper-connections, LM head:** plain 8-bit with an fp16 scale per 32 weights (Q8_32).
* **KV cache:** its own 4-bit "RotG4", 5,760 bytes a token for Qwen4 (0.78 GB at 128K).
* **Drafters:** DFlash2 (a 0.4 GB block drafter) for Qwen4; a "SHEAD" draft head for Qwen3.8.

Files used, from [yasakani-dev/Qwen4-35B-A3B-YASAKANI](https://huggingface.co/yasakani-dev/Qwen4-35B-A3B-YASAKANI):

| File | Size | |
|---|---|---|
| `qwen4-35b-a3b-max-quality-32gb-v2.yskn` | 19.2 GB (17.9 GiB) | the model, "max-quality" tier for 32 GB cards |
| `qwen4.ple4` | 10.6 GB | the Engram n-gram table at 4 bits, read from the SSD (`--ple-mode mmap`, ~1.5 GB resident) |
| `q4_dflash2_q8.yskn` | 0.42 GB | DFlash2 drafter |

For comparison, the llama.cpp default here is Unsloth UD-Q6_K_XL (26 GB plus a 21.8 GB Engram shard at Q8_0).
YASAKANI's README publishes its own KL numbers for these tiers on the RTX 5090 (0.0216 for max-quality, 0.0822 for
Unsloth UD-Q4_K_XL, against its own reference); they were not re-measured here.

The project ships an AMD build (HIP, merged from a community PR) for **Qwen3.8 only**. Qwen4 is ~22,000 lines of CUDA
with inline PTX (`mma.sync`, `ldmatrix`, `cp.async`, cache hints, programmatic dependent launch) and CMake refuses it
without CUDA.

## Qwen3.8-27B: the shipped HIP build works and is fast

`yasakani verify` and `yasakani selfcheck` pass for the quality (11.5 GiB) and max-quality (14.6 GiB) tiers. The
selfcheck compares this card's predictions with the RTX 5090's reference: same top token at 99.6% of 285 positions,
none changed where the 5090 was sure, NLL within 0.004 on average.

Same 4 prompts (`explain`, `code`, `story`, `proof`), 512 tokens, greedy, thinking off, 2 runs each
([`llama_bench_match.py`](benchmarks/yasakani/llama_bench_match.py) sends YASAKANI's bench prompts to the router):

| Engine | Weights | Draft | explain | code | story | proof | **mean** |
|---|---|---|---:|---:|---:|---:|---:|
| YASAKANI | quality (11.5 GiB) | SHEAD | 143.6 | 244.1 | 88.8 | 198.9 | **168.8** |
| YASAKANI | max-quality (14.6 GiB) | SHEAD | 136.5 | 201.0 | 78.7 | 173.9 | **147.5** |
| llama.cpp | Q8_0 | MTP | 46.1 | 51.2 | 34.0 | 51.5 | **45.7** |
| llama.cpp | Q8_0 | none | 19.6 | 19.6 | 19.6 | 19.6 | **19.6** |

3.2-3.7 times llama.cpp's speed on the same card, at lower precision than Q8_0. The edit tasks of `yasakani bench
--edit`, where the drafter copies long unchanged spans, run at 363-450 tok/s (15.4-15.8 tokens a pass). The bench's
`--no-draft` did not switch the drafter off in 0.6.5 (identical tokens per pass), so there is no YASAKANI number
without a drafter for Qwen3.8.

**The speed costs some quality.** The max-quality file is 14.6 GiB against 28.6 GB for Q8_0: YASAKANI's own KL
against BF16 (RTX 5090, 20 windows of thinking text) is 0.0040 for max-quality and 0.0122 for the quality tier, the level of
Unsloth UD-Q4_K_XL (0.0041) and of a 3-bit GGUF; Q8_0 is far closer. Against a Q4 GGUF of the same fidelity
llama.cpp would be faster than the Q8_0 above, so the fair lead is smaller than 3.2x.

[agent-eval](agent-eval.md) of max-quality, 2026-12-06, sampled as the llama.cpp run (temperature 1.0, top-p 0.95,
top-k 20, also YASAKANI's default; SHEAD drafts while sampling), thinking off, 128K, shipped HIP build
([script](benchmarks/yasakani/run-agent-eval-qwen38.sh)):

| | runs pass | tasks 3/3 | false claims | correct when "done" | synthetic / real | turn limit | wall / run | all 63 runs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| llama.cpp Qwen3.8 UD-Q6_K, layer split | 42/63 (67%) | 11/21 | 4 | 37/41 | 26/30 / 16/33 | 22 | 132 s | 139 min |
| llama.cpp Huihui-Qwen3.8 UD-Q6_K_XL | 42/63 (67%) | 10/21 | 6 | 39/45 | 24/30 / 18/33 | 17 | 135 s | 142 min |
| **YASAKANI Qwen3.8 max-quality** | **37/63 (59%)** | 9/21 | 5 | 31/36 | 25/30 / **12/33** | 27 | **60 s** | **63 min** |

Five passes fewer, inside this eval's noise (about 6 of 63) but all of it on the real repositories (12/33 against
16-18), with more runs out of turns (27 against 17-22). It finished in under half the time. Read it as "probably a
little worse than Q6, as the KL suggests", not as proven; the Qwen4 file, by contrast, was level with llama.cpp's Q6.

## The Qwen4 port

25 files, +1,870 lines, all under `YSKN_HIP` so the CUDA build is unchanged:

* **Stand-ins for PTX** (`src/hip/compat/`): `mma.sync` m16n8k{16,32,8} as wave32 shuffles that keep the PTX fragment
  layout (later DPP `quad_perm` broadcasts), `ldmatrix`/`cp.async` emulation, software FP4/FP8 conversion, plain or
  non-temporal loads for the cache hints, agent-scope atomics for the grid barriers, PDL as a no-op. A unit test checks
  the stand-ins against scalar references.
* **Off on HIP:** chunk-64 GDN prefill (needs 85 KB of LDS; RDNA4 has 64 KB) and the FP4 block-scale tensor-core MoE
  path (never selected for these files).
* **RDNA4 kernels** where the stand-ins were slow: per-lane `sdot4` for the M=1 MoE and GEMVs, a deferred k-slice
  int8 accumulator for the M=8 verify path, a row-per-wave Q8 GEMV for M=2..8, and launch fusions (below).

| Step | Decode, no draft | With DFlash2 |
|---|---:|---:|
| First coherent output | 51.6 tok/s | |
| M=1 MoE on `sdot4` | 104 -> 115 tok/s | |
| M=8 verify path 47.6 -> 15.8 ms a round | | 168 tok/s |
| M=1 launch fusions | **126-129 tok/s** | **187 tok/s** |
| 8-token verify: bf16 linears and hyper-connections without the `mma` stand-ins (roadmap Phase 1a/b, later 2026-12-06) | unchanged | ~220 tok/s (pass 19.4 -> 16.7 ms) |

The last row is measured as milliseconds per verify pass, alternating the old and new kernels with a switch
(`YSKN_HIP_BF16MT`, `YSKN_HIP_HC8`), because tokens per pass vary between runs (the drafted path is not
bit-reproducible). The same day's runs before the change gave a bench mean of ~200 tok/s, not 187, so the gain
is ~10%, not 18%. Output checked with `qwen4_dbg` (1-token vs 8-token residual stream).

Every decode change was checked for bit-identical output: 4 prompts x 600 tokens through the server, greedy, draft
off, identical to the text before the change.

### Speed against llama.cpp

Same 4 prompts, 512 tokens, greedy, thinking off, 2 runs; llama.cpp on the router's
`qwen4-35B-A3B-q6-vision-128k` preset (UD-Q6_K_XL, both cards, MTP n-max 2):

| Engine | Draft | explain | code | story | proof | **mean** | tokens / pass |
|---|---|---:|---:|---:|---:|---:|---:|
| **YASAKANI max-quality** | DFlash2 | 159.8 | 253.9 | 98.9 | 235.8 | **187.1** | 2.1-5.1 |
| YASAKANI max-quality | none | 125.4 | 126.2 | 124.8 | 128.5 | **126.2** | 1 |
| llama.cpp UD-Q6_K_XL | MTP 2 | 95.5 | 103.7 | 74.1 | 98.8 | **93.0** | |

2.0 times llama.cpp with drafters on both, and 1.36 times with none against llama.cpp's MTP. For scale, the README
gives 275 tok/s without a draft and 562 with DFlash2 on the RTX 5090, which has 2.8 times the R9700's memory bandwidth.

### Depth

Real code (llama.cpp source) as the prompt, 256 tokens out, one run each:

| Context | Prefill | Decode, no draft | Decode, DFlash2 |
|---|---:|---:|---:|
| 12,648 | 952 tok/s | 119.0 | 155.7 (3.51 / pass) |
| 51,835 | 840 tok/s | 111.1 | 149.6 (3.20 / pass) |
| 97,645 | 804 tok/s | 103.8 | 153.4 (3.56 / pass) |

| llama.cpp UD-Q6_K_XL + MTP ([qwen4-35B-A3B.md](qwen4-35B-A3B.md)) | Prefill | Decode |
|---|---:|---:|
| 16,863 | 3,755 tok/s | 90.1 |
| 69,663 | 2,833 tok/s | 73.7 |
| 123,903 | 2,242 tok/s | 61.4 |

* **Generation holds up better than llama.cpp's**: 87% of the 12K speed at 98K without a draft, where llama.cpp keeps
  68% from 17K to 124K. A synthetic sweep (`qwen4_cli`, before the last decode round) put the cost of depth at
  8.8 ms a token at 512, 9.7 at 32K, 10.6 at 128K and 11.2 at 200K.
* **Prefill is 2.5-4 times slower** than llama.cpp's. The synthetic sweep read 1,400-1,650 tok/s to 64K with a
  repeated token, so part of the gap on real text is likely the Engram table read from the SSD at random rows. The
  CUDA build's 3x prefill work (chunk-64 GDN) is off on HIP for lack of LDS.
* Draft-on speed follows draft acceptance (3.2-4.2 tokens a pass in these runs), so those numbers move by ±15%
  between runs.

## Quality: agent-eval and code-quality (2026-12-06)

[`agent-eval`](agent-eval.md), the same 21 tasks x 3 repeats, harness and limits as the llama.cpp runs, thinking
off, served at 128K (`yasakani serve --max-ctx 131072 --ple-mode mmap`, DFlash2 loaded). The harness sends no sampling
settings by default, so the first run got YASAKANI's default for Qwen4: **temperature 0**. The baseline ran at the
model card's temperature 1.0, top-p 0.95, top-k 20 (the router preset), so the run was repeated with those values
sent in every request (`agent_eval.py run --temperature 1.0 --top-p 0.95 --top-k 20`, added for this).

| | runs pass | tasks 3/3 | false claims | correct when "done" | real / synthetic | turn limit | turns | wall / run | tokens / run |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| llama.cpp UD-Q6_K_XL, temp 1.0 | 50/63 (79%) | 13/21 | 0 | 38/38 | 21/33 / 29/30 | 25 | 31.0 | 96 s | 6.7K |
| **YASAKANI max-quality, temp 1.0** | **51/63 (81%)** | **16/21** | 1 | 41/42 | **23/33** / 28/30 | 21 | 28.5 | 86 s | 5.4K |
| YASAKANI max-quality, greedy (its default) | 34/63 (54%) | 7/21 | 2 | 23/25 | 9/33 / 25/30 | 38 | 34.3 | **45 s** | 6.0K |

* **At the same sampling it is level with llama.cpp's Q6** (one run apart is noise on this eval, about 6 of 63).
  Gains on tomlkit `multiline-comment` 3/3 (llama.cpp 1/3) and click `func-type-message` 3/3 (2/3), losses on
  sqlparse `begin-end-split` 0/3 (2/3) and `slow-dedupe` 1/3 (2/3). Its one false claim was on `slow-dedupe`.
* **Greedy is what breaks it.** 38 of 63 runs ran out of turns, many repeating one command word for word (the last 5
  turns of `dst-scheduler` r1 are the same 30-line script). The real-repo tasks fell from 23/33 to 9/33. YASAKANI
  defaults Qwen4 to greedy because DFlash2 only drafts then (`use_spec = ... temperature <= 0.0`,
  `qwen4_runner.py`); a client that sends no sampling settings gets the fast and worse setting.
* **Speed under sampling:** 90.8 min for the 63 runs against 101 for llama.cpp. Greedy took 47.5 min, but that is
  partly the shorter, looping runs, not only the drafter.

`code-quality-test.py` (7 stdlib functions, 50 hidden checks, thinking off, temperature 0 for both, `--max-tokens
30000`, [output](benchmarks/yasakani/code-quality-qwen4-maxq-hip.txt)): **43/50** (5/7 clean) against 36/50 for the
llama.cpp Q6. One greedy sample each: YASAKANI was clean on `urljoin` (9/9, llama.cpp 5/9) and got `glob_match` 6/8
where llama.cpp timed out (0/8), and lost `textwrap` (1/6 against 4/6).

The DFlash2 drafter is lossless at temperature 0 in principle, but the verify path sums with float atomics, so
greedy output with the drafter on is not bit-reproducible (it diverges within 30-80 tokens between runs).

## Inkling-2 Mini: a second port (2026-12-06)

YASAKANI's Inkling-2 engine (`src/inkling2`, ~16,700 lines, CUDA-only upstream) builds for HIP on the branch
`hip-inkling2` (`-DYSKN_HIP_INK2=ON`), reusing the Qwen4 port's shims. The changes: the `mma.sync` / `ldmatrix` /
`cp.async` helpers of flash attention, packed prefill and the vision tower, which were guarded by
`#if __CUDA_ARCH__ >= 800` and so compiled to **empty functions** on HIP (a build with no error that gives garbage),
get the stand-ins of the Qwen4 port; PTX L2 prefetches and the persisting-L2 window are off; and one kernel needed a
non-null pointer for an argument it never reads, because ROCm 7.2's clang segfaults in `simplifycfg` on it.

Weights: [`yasakani-dev/Inkling-2-Mini-YASAKANI-quality`](https://huggingface.co/yasakani-dev/Inkling-2-Mini-YASAKANI-quality),
15.05 GB plus a 4-layer MTP drafter. Raw output: [`run-inkling-hip-smoke.log`](benchmarks/yasakani/run-inkling-hip-smoke.log).

* `yasakani selfcheck` against the RTX 5090 reference: **pass on the standard path and on the fast path** (4-bit
  RotG4 KV cache, `--fast on`; `auto` leaves it off on AMD because nvidia-smi gives no compute capability). English,
  Japanese and code prompts, 48 tokens each, equal to the reference.
* `yasakani bench` (4 prompts, 256 tokens, greedy, fast path): **93.4 tok/s** with the MTP drafter (1.0-2.9 tokens a
  pass). `--no-draft` does not switch the drafter off in 0.6.5 (as for Qwen3.8), so there is no number without it.
  For scale: llama.cpp 54 tok/s (router build) and 62 (`inkling2-strata-ideas`), Strata 68, all Q8.
* The engine opens HIP device 0 whatever `--device` says; with the RX 9070 XT as device 0 the first try ran out of
  memory. `HIP_VISIBLE_DEVICES=1` puts it on the R9700.
* Not yet measured: agent-eval (Inkling Q8 on llama.cpp: 47/63), prefill and depth, vision.

## What the decode work found

Traced with an `LD_PRELOAD` roctracer tool ([`ktrace-m1.txt`](benchmarks/yasakani/hip-port-2026-12-06/ktrace-m1.txt)):

* **The large matrix kernels were already at the memory limit**: qkvz 590-630 GB/s, the LM head 627 GB/s (the
  R9700's peak is ~640). The exception was the 2048x4096 output projection at ~380 GB/s; a GEMV with the activation
  row held in registers does 572 GB/s and was made bit-identical to the original by keeping its lane-to-block order.
* **The rest was launch count.** A dependent kernel launch costs ~2.3 µs inside a HIP graph on this card, and a
  token took ~900 launches. On the 5090 the engine hides this with programmatic dependent launch (the next kernel
  loads its weights while the previous one finishes), which has no HIP equivalent. The fix was to merge chains into
  one launch: later blocks load their weights, then spin on a counter the earlier blocks bump. Blocks are dispatched
  in index order, so producers are resident or finished before any consumer waits. HC down+up, the MoE
  W13 -> SwiGLU -> W2 chain, router + top-8 route, and qkvz + `gdn.ab` each became one launch, and the activation
  quantisation moved into the GEMV.
* **The Infinity Cache does not help streaming weights.** Reads of weights already in the 64 MB cache run at
  1.3-1.65 TB/s, but prefetching the next layer from a second stream gained 8 of 54 µs in the best synthetic case and
  lost time with cached loads, so it was dropped.
* Before these changes, 1-7% of fresh processes decoded at exactly half speed for the whole run (same clocks, ~160 W
  instead of 225 W). After them, 0 of 60. The cause was not found.

## Limits

* One card: YASAKANI runs one GPU per model, so the RX 9070 XT sits idle (llama.cpp's Q6 uses both).
* With the drafter on, output is not bit-reproducible: the M=8 verify path sums with float atomics, and the model
  turns 1e-7 differences into different tokens within 30-80 tokens. Without the drafter, decode is deterministic.
* Vision and KL divergence against BF16 were not measured here (the KL figures above are YASAKANI's). The ports are not upstream.
* Where the remaining speed is: [`docs/hip-roadmap.md`](https://github.com/kr4ckhe4d/yasakani/blob/hip-qwen4/docs/hip-roadmap.md) (decode is at 61-65% of the 3.03 GB-per-token bandwidth ceiling; a drafted verify pass costs 2.4x a
  single-token step, about 4 ms of it in four kernel groups).
