# Hyperloom on Radiance: AI agents tuning Qwen4 decode, no gain

Measured 2026-12-17. [Hyperloom](https://github.com/AMD-AGI/Hyperloom) (AMD-AGI, 1.2.1) runs Claude agents that
change an inference server's code or settings, measure every change on the GPUs, and keep what beats a noise bar.
This page points it at **Radiance serving Qwen4-35B-A3B IQ6R on both cards** (the router's main model, 366 tok/s
decode), to see whether agents find speed the hand tuning in [radiance-qwen4-profile.md](radiance-qwen4-profile.md)
missed.

Raw output, scripts and the local Hyperloom patch: [`benchmarks/hyperloom-radiance/`](benchmarks/hyperloom-radiance/).
Every test is in [`results.tsv`](benchmarks/hyperloom-radiance/results.tsv).

**Verdict: nothing to adopt.** Over three sessions the agents ran 16 tests. Under the router's own sampling settings,
none helped: three were flat (+0.01% to +0.07%) and three were 5-8% slower. One change was kept, under a greedy
objective: **greedy draft depth 3 -> 4, +2.0%**. But Radiance only uses that depth for greedy requests (temperature
0), and the router samples at temperature 1.0, so it measured +0.07% once the benchmark sampled. After six sampled tests
the agent recorded its two directions as exhausted, and nothing ran for the next three hours.

---

## Setup

- **Server:** Radiance 2.9.0 (fork commit acd90986), built from source inside a container per test, tensor parallel
  over the RX 9070 XT and the R9700 (tp 2). The settings are the router preset's
  ([`radiance/qwen4-35B-A3B-iq6r.yaml`](radiance/qwen4-35B-A3B-iq6r.yaml)): MTP drafting, adaptive draft depth,
  `RADIANCE_HC_QUANT_E4M3=1`, 6.5 GiB host pool.
- **Hyperloom mode:** `--workload scriptable --framework custom`. Each test gets a copy of the Radiance tree with the
  agent's patch. [`custom_r9700.sh`](benchmarks/hyperloom-radiance/scripts/custom_r9700.sh) syncs it into the build
  tree, rebuilds incrementally (12 s with nothing changed, about 1.5 min after a model `.cpp` change), loads the model
  and runs [`radbench.py`](benchmarks/hyperloom-radiance/scripts/radbench.py). A test takes about 5.5 minutes.
- **Objective:** decode tok/s over four prompts (explain, code, story, proof) x 512 tokens x 2 runs, thinking off,
  token-weighted. The first two sessions decoded greedily; the third sampled as the router does (temperature 1.0, top-p
  0.95, top-k 20, a fixed seed per prompt).
- **Quality gate**, on every test: KLD against the BF16 reference (32 prompts x 160 tokens, top-20, teacher-forced)
  at most 0.0315; top-1 agreement at least 95%; MTP draft agreement at least 96% (1,536 positions of greedy output
  re-checked token by token); warm ~8K-token prefill at least 10K tok/s; no empty or looping answers. Stock measures
  KLD 0.02831, top-1 95.95%, draft agreement 97.85%, prefill about 12K tok/s. All 16 agent tests passed it.
- **Noise:** Hyperloom keeps a change only if it beats the baseline by 0.6%. Three baseline loads spread 0.03-0.07%.
  Sampled decode with fixed seeds repeats: two loads gave the same tokens per prompt and 397.49 vs 397.38 tok/s, once
  one untimed sampled answer warms up first (without it, the first sampled answer of a load ran at 214 or 408 tok/s
  against a steady 418).

## Results

Baselines: 364.4 tok/s (session 1, greedy), 365.5 (session 2, greedy), 397.6 (session 3, sampled). Sampled answers
decode faster here than greedy ones, so the sessions are not comparable with each other.

| Session | Change the agent tested | Decode tok/s | vs baseline |
|---|---|---:|---:|
| 1, greedy | `RADIANCE_TUNE` nthreads=256 on the fused all-reduce | 363.4 | -0.27% |
| 1, greedy | `RADIANCE_TUNE` nblocks=8 on the fused all-reduce | 364.6 | +0.04% |
| 1, greedy | `RADIANCE_HC_G=0` (hyper-connection read without its decode form) | 339.3 | -6.9% |
| 2, greedy | `HSA_NO_SCRATCH_RECLAIM=1` | 365.4 | -0.02% |
| 2, greedy | **greedy draft depth 3 -> 4** (`core/engine_draft.cpp`) | **372.9** | **+2.0%, kept** |
| 2, greedy | greedy draft depth 5 | 372.8 | +2.0% |
| 2, greedy | greedy rows follow the adaptive stop rule | 353.5 | -3.3% |
| 3, sampled | greedy draft depth 4 (replay) | 397.9 | +0.07% |
| 3, sampled | load-aware draft depth at one sequence (`RADIANCE_DRAFT_DEPTH_LOAD_FROM=1`) | 371.2 | -6.6% |
| 3, sampled | draft-depth stop threshold 0.85 -> 0.6 | 365.2 | -8.1% |
| 3, sampled | traversal verification (`RADIANCE_DRAFT_VERIFY=traversal`) | 375.9 | -5.4% |
| 3, sampled | MoE IQR down projection: pipeline a wave's two weight tiles (`libr4d/r4d_moe_iqr.hip`) | 397.6 | +0.01% |

Session 1 could only change settings (see below). The draft-depth patch it wrote was refused before it ran.

**What the agents found.** Most of their tests were on MTP drafting. Radiance gives greedy rows a fixed draft depth of 3 (`std::min(3, max)`), so a deeper chain pays at
temperature 0: depth 4 +2.0%, depth 5 no further. Every change to how *sampled* rows draft or verify was slower at
one sequence: a lower stop threshold, the load-aware depth rule and traversal verification. So Radiance's defaults for sampled decode look right for this model on
these cards. The one kernel change, overlapping weight fetches in the MoE down projection (about 7% of a step), was
bit-identical and flat. The agent then surveyed the other hot kernels (MoE GEMM, the quantised GEMMs, the
hyper-connection read) and judged none likely to clear 0.6% with a change it could make and check in one session.

## What it took to run

Hyperloom's `custom` framework assumes a Python package that is never rebuilt, and it refuses mixed GPUs. Running it
on Radiance needed three local patches to Hyperloom
([`hyperloom-local.patch`](benchmarks/hyperloom-radiance/hyperloom-local.patch)) and some workarounds in the script:

- **Mixed cards.** The RX 9070 XT and R9700 are the same chip (gfx1201, 64 CUs) with 16 and 32 GB. Hyperloom refused
  them as "not one kind of card", at session start and again in each test's preflight. The patch accepts cards of the
  same architecture and CU count when `HYPERLOOM_ALLOW_SAME_ARCH_CARDS=1` is set.
- **C++ and HIP edits.** For `custom`, Hyperloom treats C, C++, CUDA, HIP sources and headers as files no patch can
  reach. That left session 1 with settings only. Its agent wrote the draft-depth patch twice (in a `.cpp` and in a
  header), had both refused, and declared the branch exhausted after three tests. The patch makes those files
  patchable, since this script rebuilds every test. Build files stay locked.
- **"Did the test run the patch" check.** Hyperloom confirms a test used its copy of the tree by watching for a
  *Python* process opening those files. A C++ build reading them does not count, so the first session's three
  baselines (364 tok/s, all valid) were thrown out. The fix is a Python sync step
  ([`sync_tree.py`](benchmarks/hyperloom-radiance/scripts/sync_tree.py)) that reads every file of the copy.
- **Quality reference.** A baseline must leave a file in a `quality_ref/` folder Hyperloom names in
  `HYPERLOOM_QUALITY_REF_WRITE`, or the session stops after its baselines. This is not in the docs for custom scripts.
  The script copies its own report there; the gate still compares against the BF16 reference.
- **Profiles.** Hyperloom's profile step expects a PyTorch trace and reports "profile not available on this
  backend" for Radiance's per-op table. That is a soft failure: agents work without one or time ops themselves.

Each launch problem showed up only after the three baselines, about 17-25 minutes in.

## Cost

Hyperloom's agents and its judge run on the same Claude subscription as interactive use. The agents' spend, at API
prices as Hyperloom reports it: $6.14 in session 1, $6.43 in session 2 and $11.22 in session 3, about $24 for 4.9 GPU
hours. The judge comes on top: it is called every 10 minutes even when no branch is open, so session 3 kept calling it
for three hours after the agent gave up, until the subscription's 5-hour limit refused it. A session should be stopped
by hand once its branches report nothing to test.
