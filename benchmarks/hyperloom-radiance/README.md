# Hyperloom on Radiance: Qwen4-35B-A3B IQ6R, both cards

[Hyperloom](https://github.com/AMD-AGI/Hyperloom) (`~/code/Hyperloom`) run as `--framework custom` on the Radiance
fork (`~/code/radiance`, 2.9.0): its agents edit Radiance's source, and every test rebuilds it, serves Qwen4 IQ6R the
way the router does, and measures it. Set up 2026-12-17.

## Pieces

| file | what |
|---|---|
| `Dockerfile` | `hyperloom-radiance`: Radiance's own `build` stage (`docker/build.sh --target build -t gfx1201`: ROCm 10.1 dev, the VOPD-repeatable compiler, `/src` + configured `/build`) plus Python tools; Hyperloom goes into `/opt/hl` with ROCm torch (its installer requires one) |
| `launch.sh` | `container` (start + install), `test` (one entrypoint run by hand), `run HOURS` (a session: stops the router, restarts it after, points the :8765 viewer at the session) |
| `scripts/custom_r9700.sh` | the entrypoint: copy the snapshot into `/src` by content (ninja then rebuilds only what changed; ccache in `/mnt/fast/hyperloom/radiance-ccache`), install, serve tp 2 with the router's config + `RADIANCE_HC_QUANT_E4M3=1`, measure; `PROFILE=1` serves with `profile-ops` |
| `scripts/radbench.py` | objective + quality gate, written as `inferencex_result.json` |
| `calib-prefill*.sh`, `prefill-probe.py` | the prefill checks behind the gate's floor |

## Objective and gate

Objective: single-stream decode tok/s, 4 bench prompts x 512 tokens x 2, greedy, thinking off, MTP on (engine-bench.py's
decode test). Gate, all must hold: KLD against the Qwen4 BF16 chat reference (chat-kld.py method, 32 prompts, top-20)
<= 0.0315; top-1 >= 95%; drafting check (greedy answers generated with drafting re-scored one token at a time) >= 96%;
prefill ~8K (warm, mean of 2) >= 10,000 tok/s; no empty or looping answers.

## Calibration (stock 2.9.0 source build, 2026-12-17)

| | value |
|---|---:|
| decode | 366.1 tok/s (= the router's 366) |
| KLD / top-1 | 0.02831 / 95.95% (= 0.0283 measured on the released image) |
| drafting check | 97.85% (1,536 positions) |
| prefill ~8K, warm | 11.4-12.1K tok/s, same as `stilldeadcode/radiance:2.9.0` with or without E4M3 |
| one test | ~5.5 min (12 s build when nothing changed, ~1.5 min when one Qwen4 source file did; ~60-85 s load) |

The first long prompt after a load is cold (3.0K to 11.4K tok/s across loads), so radbench sends one unmeasured
long prompt first. The source build and the released image give bit-identical quality numbers.

## Local Hyperloom patch (uncommitted in ~/code/Hyperloom)

Hyperloom runs a session on one kind of card only, checked twice: `one_kind` (hyperloom_common/gpu_card.py) when it
describes the session's card, and `check_hardware` (hyperloom/measure/runner/hardware.py) before every test. The
9070 XT (16 GB) and the R9700 (32 GB) are both gfx1201 with 64 CUs but differ in memory, so both refused. Both now
accept same-arch, same-CU cards when `HYPERLOOM_ALLOW_SAME_ARCH_CARDS=1` (launch.sh sets it); the session is filed as
r9700. `git -C ~/code/Hyperloom diff` shows the two hunks; a Hyperloom update must carry them over. Launch also needs
`--precision` (a .rad has no config.json; fp8 is the label used) and the image named via HYPERLOOM_ACTIVE_IMAGE_REF/DIGEST.

Third local change: `component_layout_custom` in src/hyperloom/common/outside_facts/packs/default.yaml lists C, C++,
CUDA, HIP sources and headers as `native`, which Hyperloom refuses to patch for `custom` ("no build of the checkout
exists"). Here the entrypoint rebuilds the test's copy every run, so those entries are removed (build definitions stay
refused). Without it the agents can only try environment settings: the 2026-12-17 09:55 session's agent tried three
(all-reduce nthreads 256 -0.27%, nblocks 8 +0.04%, RADIANCE_HC_G=0 -6.9%) and declared the branch exhausted.

Other launch lessons: the baseline must leave a file in the folder of HYPERLOOM_QUALITY_REF_WRITE (custom_r9700.sh
copies its report there); Hyperloom only counts files opened by Python processes as "ran the test's copy", so the
source sync is Python (sync_tree.py); profiling ends "not available on this backend" (no torch trace), which is soft.

Objective changed 2026-12-17 12:40 AWST: decode is now sampled as the router serves it (temperature 1.0, top-p 0.95,
top-k 20, seed 1000+prompt index) after a greedy session's first kept change (+1.99%, RADIANCE_DRAFT_LAWLESS_DEPTH)
turned out to touch only greedy rows. One untimed sampled answer warms up first (the first sampled answer of a load ran
at 214 / 408 vs 418 tok/s steady). Calibration, stock build: 397.49 and 397.38 tok/s in two loads (0.03%), same
tokens per prompt; quality gate unchanged (it stays greedy and teacher-forced).

## Outcome (2026-12-17)

No gain. Sampled session MB-20261217T044236Z-a0787d70 (12:42-16:45 AWST, stopped by hand): baseline 397.6 tok/s
(noise 0.06%); six agent tests 13:04-13:54, three flat (397.5-397.9) and three slower (365, 371, 376), all passing
the quality gate. At 14:33 the agent recorded its two directions as exhausted (draft-depth/verify policy; a kernel
survey that found no lever likely to clear 0.6%) and tested nothing more. The greedy session before it kept one
change, +1.99% from RADIANCE_DRAFT_LAWLESS_DEPTH, which touches greedy rows only (+0.07% under sampling).

Cost: Hyperloom's agent and its judge (a call every 10 minutes, even with no branch open) use the same Claude
subscription as interactive work; this session reached about $11 at API prices and the judge kept calling after the
agent gave up, until the 5-hour limit refused it. Stop a session once its branches report nothing to test.
