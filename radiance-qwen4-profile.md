# Radiance Qwen4 decode, profiled: what the llama.cpp fusions would add

2026-12-12. The question: can the llama.cpp Qwen4 decode fusions ([qwen4-llama-decode.md](qwen4-llama-decode.md),
67 -> 108 tok/s) be ported to Radiance? To answer it, Radiance 2.9.0 serving the router's Qwen4-35B-A3B IQ6R was run
with `profile-ops: true`, which times every op, and its decode step was compared against the llama.cpp trace.
Scripts and output: [benchmarks/radiance-profile](benchmarks/radiance-profile/) (`profile.sh`, `summarize.py`).

**Summary:** Radiance already does what those fusions do: 640 launches a token against llama.cpp's ~1,010 after all
22 steps, and 120.6 tok/s without a drafter on the R9700 against 107.8. The profile found one large cost
the llama.cpp build does not pay: the hyper-connection mixing weights are stored in BF16, about 640 MiB of every
decode step, where llama.cpp reads them as Q8_0. Radiance already has a switch that quantises them to FP8 (E4M3) at
load, `RADIANCE_HC_QUANT_E4M3=1`, off by default. With it, plain decode goes **120.6 -> 131.1 tok/s (+8.7%)** and
the router's setup **316 -> 366 tok/s (+16%)**, at the same KLD against BF16 (0.0280 -> 0.0283, inside ± 0.0016).

## How the two engines compare

R9700 alone, no drafter, greedy, thinking off, 4 prompts x 512 tokens
([engine-bench.py](benchmarks/radiance-q6/engine-bench.py)).

| | decode | launches a token |
|---|---:|---:|
| llama.cpp UD-Q6_K_XL, upstream | 67.0 tok/s | ~2,400 |
| llama.cpp, the qwen4-decode branch (22 steps) | 107.8 tok/s | ~1,010 |
| Radiance 2.9 IQ6R | 120.6 tok/s | 640 |
| Radiance 2.9 IQ6R, `RADIANCE_HC_QUANT_E4M3=1` | **131.1 tok/s** | 640 |

Most of the llama.cpp fusions already have Radiance equivalents in its Qwen4 plugin (`arch/qwen4exp_fp8`):

| llama.cpp step | Radiance |
|---|---|
| 4, 15, 16: hyper-connection mix in two kernels, combine folded in | `hc_write_read`: the previous connection's write and this one's read in one launch (`RADIANCE_HC_WRITE_READ`, on by default) |
| 5, 9, 10, 14, 19: hand q8_1 activations to the next matmul | each block quantises its own output for the next (`gated_had_quant_i8g`), activations int8 with a Hadamard rotation |
| 6: shared-expert gate | `moe_gather` does the routed weighted sum, the sigmoid gate and the add |
| 7, 8, 9: GDN input, convolution and output | `gdn_conv_recurrent_update_had`: one kernel for the convolution, state update and norms |
| 12, 19: attention key cache, output gate | `qk_norm_rope_gate_kv_store`, `attn_paged_gate_had_quant` |
| 17: sparse attention at depth | QSA indexer |
| launch overhead (HIP graphs) | its own AQL backend with chained launches, no HIP runtime per launch |

## Where a Radiance decode step goes

`profile-ops` synchronises around every launch, so profiled steps are slower (77 tok/s against 120.6) and small
kernels look longer than they are. The shares are what to read. R9700 alone, no drafter, per decode step:

| op | launches | ms | share | what it reads |
|---|---:|---:|---:|---|
| `gemm_nt_q` (int8 trunk matmuls) | 152 | 2.96 | 27% | GDN in/out at ~550 / ~400 GB/s, shared expert at 130-230 GB/s |
| `moe_gemm_q` (8 routed experts, 6-bit trellis) | 80 | 2.08 | 19% | ~460-490 GB/s |
| `hc_write_read` (80 connections) | 78 | 2.03 | 18% | 8 MiB of BF16 mix weights each, ~320 GB/s |
| `logits_gemm` (int8 LM head) | 1 | 0.83 | 7% | 0.49 GiB at ~620 GB/s |
| router, GDN, quantise, gather, attention and the rest | ~330 | 3.2 | 29% | |

The BF16 hyper-connection weights stood out: 78 launches of 26 µs, against 8 µs for llama.cpp's Q8_0 mix after
its fusions. The model stores them as BF16 (`blk.N.{attn,ffn}_hc_{down,up}.weight`, 4 MiB each, `rad-info`). With
E4M3 the same op takes 18 µs and 13.6% of the step. On both cards each GPU reads the full mixing weights, so there
the mix was 18% of rank 0's step as well (`hc_read`, 29 µs a call), which is why the router setup gains more.

## The E4M3 switch

`RADIANCE_HC_QUANT_E4M3=1` (docs/GUIDE.md) quantises each mixing matrix to E4M3 rows with an f32 scale per 128
columns as the model loads, and `hc_write_read_e4m3` reads them. No conversion is needed.

| | decode, R9700, no drafter | decode, router setup (both cards, MTP up to 6) |
|---|---:|---:|
| default (BF16 mix) | 120.6 tok/s | 316.4 tok/s |
| E4M3 mix | **131.1 tok/s (+8.7%)** | **366.3 tok/s (+15.8%)** |

Without a drafter the four prompts move together (+8.5 to +9.0% each). With the drafter they move by +13% to +27%,
because the greedy text changes early and the drafter's acceptance changes with it.

Quality, the router setup against the Qwen4 BF16 chat reference ([chat-kld.py](benchmarks/chat-kld.py), 32 prompts,
top-20, the same reference as [radiance-qwen4.md](radiance-qwen4.md)):

| against BF16 | mean KLD | median | 99% | same top token |
|---|---:|---:|---:|---:|
| Radiance 2.9 IQ6R | 0.02804 ± 0.00158 | 0.00014 | 0.494 | 95.80% |
| Radiance 2.9 IQ6R, E4M3 mix | 0.02831 ± 0.00155 | 0.00017 | 0.507 | 95.95% |

The difference is well inside the error, and inside the ~0.025 that any change in summation order moves Qwen4 on
this test. Greedy output differs within the first 40-230 characters, as it does for any rounding change on this model.

## What is left to port

At 640 launches, the remaining small kernels cost little. The one llama.cpp change with a clear counterpart is
step 18, the shared expert as a 9th expert in the routed kernels: Radiance runs it as two separate `gemm_nt_q`
launches a layer (80 a step) at 130-230 GB/s, about 0.7 ms of the profiled step. Folding it into `moe_gemm_q` would
be new kernel work in libr4d (HIP) and needs a full image build. The int8 matmuls that read at ~400 GB/s (GDN
`ssm_out`, `attn_output`, 2048x4096) are the other place with headroom.

## In the router

Since 2026-12-12 the router's Qwen4 preset (`qwen4-35B-A3B-radiance-iq6r-128k`) runs with the switch on: a
`router-env: {RADIANCE_HC_QUANT_E4M3: "1"}` line in [radiance/qwen4-35B-A3B-iq6r.yaml](radiance/qwen4-35B-A3B-iq6r.yaml),
which [radiance-child.py](radiance/radiance-child.py) passes to the container as environment and removes from the
config Radiance reads. Through the router: 365.5 tok/s on the same decode test, and the old alias `qwen4-128k`
answers as before. The IQ8R preset is unchanged: its file stores these weights as E4M3 already, so the switch has
nothing to convert there, and with it on the IQ6R (366 tok/s) is faster than the IQ8R (~309) at the same KLD.
