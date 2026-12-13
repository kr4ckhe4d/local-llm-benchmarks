# Qwen4-35B-A3B with 16 experts instead of 8: no smarter, 15% fewer tokens, 20% slower decode

Measured 2026-12-13. A post going round claimed that running Qwen4-35B-A3B with **16 active experts instead of the
trained 8**, with the per-token rescale of Eq. 4 from Ebing & Glavaš, "Watch Your Norms" (EMNLP 2026,
arXiv:2612.13386), makes it **+6.2 pp smarter and 12-18% faster end to end** with no training (SGLang, one RTX PRO
6000, a 210-task battery). This page tests that in llama.cpp on the UD-IQ4_XS file: wikitext KLD and PPL per expert
count, decode speed on the two local cards, and a 194-item math battery with thinking on.

Raw output, scripts and the patch: [`benchmarks/moe-eq4/`](benchmarks/moe-eq4/). Charts are on the model page of
[`qwen4-35B-A3B-UD-IQ4_XS`](benchmarks/qwen4-35B-A3B-UD-IQ4_XS/).

**Verdict: not adopted, the claim does not reproduce here.** On 194 math problems with thinking on, two seeds each,
**k=16 + Eq. 4 scored 89.7% against stock's 91.0%** (-1.3 pp, McNemar p = 0.47) while writing **15% fewer tokens**.
Plain k=16 without the rescale is clearly worse: **-5.2 pp** (p = 0.002) and 12% *more* tokens. So Eq. 4 is what
makes k=16 usable at all, but it only gets back to stock quality, not past it. With k=16 decoding 20% slower on these
cards for one user, 15% fewer tokens does not pay for itself: about 6% slower end to end at batch 1, about 5-8%
faster from batch 8 up. At k=4, Eq. 4 does rescue the model, as the paper intended (PPL +37% -> +10%).

---

## What Eq. 4 does

With router probabilities `p = softmax(logits)` and `r` experts used at test time:

```
alpha    = sum(top_r(p)) / sum(top_8(p))
w_routed = renorm(top_r(p)) * alpha      =  p_i / sum(top_8(p))
```

The denominator stays the trained top-8 mass whatever `r` is. At `r = 16` the 8 experts the model was trained with
keep exactly their trained weights and experts 9-16 are added on top, so the routed sum is above 1. Plain `r = 16`
(llama.cpp's renormalisation over the chosen experts) instead shrinks the top 8 to make room. At `r = 4`, Eq. 4 is
"do not renormalise", so the routed sum stays below 1. The paper proposed it for `r < 8`; the post ran it the other way.

**In llama.cpp** the expert count is `--override-kv qwen4exp.expert_used_count=int:16`. Eq. 4 is a small local patch to
`build_moe_ffn` ([`eq4.patch`](benchmarks/moe-eq4/eq4.patch)): with `LLAMA_MOE_NORM_K=8` set, it multiplies the stock
weights by `alpha` per token, computed from its own softmax and sort so the fused top-k path is unchanged. Unset, it
does nothing. Identity check: k=8 with `LLAMA_MOE_NORM_K=8` gives KLD 0 against stock and the same PPL ratio as a
plain stock rerun ([`kld/k8-repeat.txt`](benchmarks/moe-eq4/kld/k8-repeat.txt)).

## KLD and PPL against stock k=8

wikitext-2, `-c 512 --chunks 100`, the router build plus the patch (`build-eq4`), both cards
([`kld/`](benchmarks/moe-eq4/kld/), [`quick.sh`](benchmarks/moe-eq4/quick.sh)):

| arm | PPL vs k=8 | KLD | same top token |
|---|---:|---:|---:|
| k=16, renormalised over 16 | **-3.5%** | 0.222 | 81.6% |
| k=16 + Eq. 4 | +0.2% | 0.167 | 83.9% |
| k=12 + Eq. 4 | -0.8% | 0.108 | 86.7% |
| k=4, renormalised over 4 | +37.1% | 0.514 | 71.4% |
| k=4 + Eq. 4 | +10.3% | 0.259 | 79.5% |

- **At k=4, Eq. 4 does what the paper says**: it cuts the PPL damage from +37% to +10% and halves KLD.
- **At k=16 it does not help PPL.** Plain k=16 has the *lowest* PPL of all arms, 3.5% under stock; with Eq. 4 PPL is
  stock's. The post's chart had the opposite order at k=16 (Eq. 4 above plain), by less than its own standard error.
- Every k=16 arm moves a lot from the trained model (KLD 0.17-0.22, a different top token 1 time in 6). That is why
  KLD cannot score this: a change that makes the model better also moves it. Accuracy has to.

## Decode speed

`llama-batched-bench`, 512-token prompt, 128 generated, warm, R9700 + 9070 XT
([`bench/`](benchmarks/moe-eq4/bench/)):

| parallel sequences | k=8 | k=16 | k=16 + Eq. 4 (this patch) |
|---:|---:|---:|---:|
| 1 | 102.2 | 81.7 (-20%) | 74.3 (-27%) |
| 8 | 291.6 | 263.0 (-10%) | 244.3 (-16%) |
| 32 | 592.5 | 549.6 (-7%) | 522.5 (-12%) |

The post measured +5.4% step time at batch 1 and +0.8% at batch 32 in SGLang. Here k=16 costs **20% at batch 1** and
7% at 32: on these cards one user decodes at 20% fewer tokens per second, so k=16 is only faster end to end if it
writes more than ~20% fewer tokens. The extra 9% of the Eq. 4 arm is this patch's ~9 small kernels per layer, not the
method; a fused version would cost what plain k=16 costs.

The first k=8 run was cold (prefill 1,006 tok/s against ~2,600 warm) and looked slower than k=16; it was rerun
([`bench/k8-cold.txt`](benchmarks/moe-eq4/bench/k8-cold.txt) is the cold one).

## Accuracy: 194 math problems, thinking on

AIME 2025 (30), HMMT Feb 2025 (30) and MATH-500 level 5 (134), `reasoning_effort: high`, temperature 1.0, top-p 0.95,
top-k 20, at most 24,576 tokens per answer (a cut-off answer counts as wrong). Graded on the last `\boxed{}` with
`math-verify` (AIME: integer match). Each arm ran with seeds 1 and 2 on the same items, so the comparison is item by
item. Runner [`eq4-eval.py`](benchmarks/moe-eq4/eq4-eval.py), analysis [`analyze.py`](benchmarks/moe-eq4/analyze.py),
rows in [`runs-mi325x/runs/`](benchmarks/moe-eq4/runs-mi325x/runs/).

| arm | AIME 2025 | HMMT Feb 2025 | MATH-500 L5 | **all, both seeds** | tokens | cut off |
|---|---:|---:|---:|---:|---:|---:|
| k=8 (stock) | 83.3% | 73.3% | 96.6% | **91.0%** (172, 181) | 1,743,600 | 23 |
| k=16 + Eq. 4 | 81.7% | 63.3% | 97.4% | **89.7%** (174, 174) | 1,485,030 (-14.8%) | 20 |
| k=16, renormalised | 76.7% | 68.3% | 91.8% | **85.8%** (164, 169) | 1,952,316 (+12.0%) | 32 |

Paired over item x seed (388 pairs), exact McNemar:

| comparison | only the first right | only the second right | difference | p |
|---|---:|---:|---:|---:|
| k=8 vs k=16 + Eq. 4 | 18 | 13 | -1.3 pp | 0.47 |
| k=8 vs k=16 | 30 | 10 | -5.2 pp | **0.002** |
| k=16 vs k=16 + Eq. 4 | 13 | 28 | +3.9 pp | 0.028 |
| *noise: k=8 seed 1 vs seed 2* | 3 | 12 | +4.6 pp | 0.035 |

- **Eq. 4 at k=16 matches stock, it does not beat it.** -1.3 pp is well inside the noise: the same stock config moved
  4.6 pp between two seeds.
- **Plain k=16 is the one real effect, and it is a loss**: -5.2 pp, mostly on MATH (96.6% -> 91.8%), with more
  cut-off answers (32 against 23). This is the arm with the *best* wikitext PPL, a reminder that PPL does not rank
  reasoning.
- **Eq. 4 against plain k=16**, +3.9 pp and 24% fewer tokens, is the direction the post reports. Its p of 0.028 is
  no stronger than the 0.035 that two seeds of the same config produced, so read it as likely, not settled.
- **Tokens**: Eq. 4 cut 15% against stock, close to the post's 18%. The cut is real; the accuracy gain is not.

**End-to-end time on the local cards**, from these token counts and the decode table above, assuming a fused Eq. 4 that
costs what plain k=16 costs: 0.85x the tokens at 0.80x the speed is **~6% slower at batch 1**, ~5% faster at
batch 8 (0.90x) and ~8% faster at batch 32 (0.93x). With this patch's unfused kernels, batch 1 is ~17% slower.

**Not tested here**: code, tool calls and Portuguese, where the post had its largest gains (Polyglot 30% -> 55%,
n=40). This battery is math only and stock already scores 91%, so a gain on harder or different tasks is not ruled
out. Thinking effort `xhigh` and k=4 + Eq. 4 accuracy were not run either.

### Where it ran

The battery ran on one AMD Instinct MI325X (AMD Developer Cloud, ROCm 7.2), upstream llama.cpp `aa16847d7c` plus
[`eq4.patch`](benchmarks/moe-eq4/eq4.patch), built for gfx942 ([`remote-setup.sh`](benchmarks/moe-eq4/remote-setup.sh),
[`remote-battery.py`](benchmarks/moe-eq4/remote-battery.py)). Arms ran one after another, one llama-server with 48
slots each: three servers sharing the GPU were several times slower. About 3.3 h of droplet time. Accuracy and token
counts only; remote speed is not reported. A 6-item smoke test on a Modal H200 is in
[`runs-h200-smoke/`](benchmarks/moe-eq4/runs-h200-smoke/) ([`modal_eq4.py`](benchmarks/moe-eq4/modal_eq4.py)).

The MI300X was out of stock in every region, so the MI325X (same gfx942) was used. The router branch also builds for
gfx942 and gave the same PPL (6.05 against upstream's 6.10, 30 chunks); upstream was used so anyone can rebuild it.
