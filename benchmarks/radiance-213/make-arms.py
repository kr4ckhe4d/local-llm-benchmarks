#!/usr/bin/env python3
"""The test setups (one yaml each, as the router's presets are written): each model's preset of 2026-12-24 (MODEL-now.yaml, Radiance 2.9.0) with the changes the first line names."""
import copy
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent; STOCK, COUPLED = "stilldeadcode/radiance:2.13.0", "radiance:coupled-drafts"


def arm(fn, base, note, change, image=STOCK, env=None, memory=None, kernels=None):
    # the presets of the two Inklings load one kernel library (kernels: libr4d); coupling needs spechub and libgeneric, so the others load all of them
    old = yaml.safe_load((HERE / f"{base}-now.yaml").read_text()); (name, entry), = old["models"].items()
    e = {**copy.deepcopy(entry), **change}; e = {k: v for k, v in e.items() if v is not None}
    conf = {"router-image": image, **({"router-env": env} if env else {}), "server": {k: v for k, v in {**old["server"], "kernels": kernels}.items() if v}, "memory": memory or old["memory"], "models": {name: e}}
    (HERE / f"{fn}.yaml").write_text(f"# {note}\n" + yaml.safe_dump(conf, sort_keys=False, width=100000, default_flow_style=None))


NEAR = {"prefix-resume": "nearest", "draft-hybrid": "off"}
CPL = {**NEAR, "draft-window": "fixed", "draft-coupling": "on"}; TRV = {**CPL, "draft-verify": "traversal"}
DEPTH = {"draft-depth": "adaptive", "draft-depth-stop": 0.05}; SFX = {"draft-suffix": "on", "draft-suffix-max": 7, "draft-suffix-min-score": 0.1}
for b in ("ink", "hink"):
    arm(f"{b}-eng", b, "the preset on stock 2.13.0, follow-ups resumed at the nearest block", NEAR, kernels="libr4d")
    arm(f"{b}-ker", b, "the same with every kernel library loaded", NEAR)
    arm(f"{b}-fix", b, "the same, always seven drafts (draft-window fixed)", {**NEAR, "draft-window": "fixed"})
    arm(f"{b}-sfx", b, "the same, and text copied from earlier in the conversation", {**NEAR, "draft-window": "fixed", **SFX})
    # (run-look/ink-nocap: a first build of the plugin that left the drafter's score cap out)
    arm(f"{b}-cpl", b, "drafts coupled to the sampling (build-plugins.sh), scores capped as the drafter was trained", TRV, COUPLED)
    arm(f"{b}-cplu", b, "the same, the cap taken over the draft logits instead", TRV, COUPLED, {"RADIANCE_INKLING2_CAP": "unary"})
    for n in (5, 10, 20, 30, 45): arm(f"{b}-s{n}", b, f"coupled, a step's drafts checked while the drafter's confidence in them holds above {n / 100}", {**TRV, **DEPTH, "draft-depth-stop": n / 100}, COUPLED)
    arm(f"{b}-win", b, "coupled, the number of drafts from the steps before (draft-window adaptive, as the preset has it)", {**TRV, "draft-window": "adaptive"}, COUPLED)
    arm(f"{b}-all", b, "coupled, its confidence decides how many drafts are checked, copied text", {**TRV, **DEPTH, **SFX}, COUPLED)
arm("gem-eng", "gem", "the preset on stock 2.13.0, follow-ups resumed at the nearest block", NEAR)
arm("gem-sfx", "gem", "the same, and text copied from earlier in the conversation", {**NEAR, **SFX})
for n in (2, 4, 5): arm(f"gem-d{n}", "gem", f"the preset on stock 2.13.0 with {n} drafts a step (3 is its own)", {**NEAR, "num-speculative-tokens": n})
for n in (3, 5, 7): arm(f"gem-cpl{n}", "gem", f"drafts coupled to the sampling (build-plugins.sh), {n} a step", {**TRV, "num-speculative-tokens": n}, COUPLED)
for n in (7, 12): arm(f"gem-all{n}", "gem", f"coupled, up to {n} drafts, its confidence decides how many, copied text", {**TRV, **DEPTH, **SFX, "draft-suffix-max": n, "num-speculative-tokens": n}, COUPLED)
for n in (20, 35, 50, 70): arm(f"gem-x{n}", "gem", f"coupled, up to 10 drafts, going on while the drafter's confidence holds above {n / 100}, copied text", {**TRV, **DEPTH, **SFX, "draft-depth-stop": n / 100, "draft-suffix-max": 10, "num-speculative-tokens": 10}, COUPLED)
for b in ("ink", "hink"):
    BEST = {**TRV, **DEPTH, "draft-depth-stop": 0.25}
    arm(f"{b}-s25", b, "coupled, a step's drafts checked while the drafter's confidence in them holds above 0.25", BEST, COUPLED)
    for n in (7, 15): arm(f"{b}-b{n}", b, f"the same, and up to {n} tokens copied from earlier in the conversation", {**BEST, **SFX, "draft-suffix-max": n}, COUPLED)
# Gemma's drafter is too sure of itself (at a stop of 0.7 it still makes 6.8 drafts, and each is right about 0.78 of the time): a later stop, or its odds softened before a draft is drawn from them
for n in (85, 95): arm(f"gem-x{n}", "gem", f"coupled, up to 10 drafts, going on while the drafter's confidence holds above {n / 100}, copied text", {**TRV, **DEPTH, **SFX, "draft-depth-stop": n / 100, "draft-suffix-max": 10, "num-speculative-tokens": 10}, COUPLED)
for n in (15, 20): arm(f"gem-q{n}", "gem", f"coupled, 5 drafts a step, drawn from the drafter's odds at temperature {n / 10}", {**TRV, "num-speculative-tokens": 5}, COUPLED, {"RADIANCE_GEMMA4_QTEMP": str(n / 10)})
# both: at temperature 2 its drafts are taken a little more often (3.70 tokens a step against 3.55), and its confidence, which the stop reads, is softened with them
for n in (40, 60): arm(f"gem-r{n}", "gem", f"coupled, up to 10 drafts drawn at temperature 2, going on while the drafter's confidence holds above {n / 100}, copied text", {**TRV, **DEPTH, **SFX, "draft-depth-stop": n / 100, "draft-suffix-max": 10, "num-speculative-tokens": 10}, COUPLED, {"RADIANCE_GEMMA4_QTEMP": "2.0"})
# every follow-up turn re-reads 2,048 tokens to fill the drafter's window again ("draft refill" in the log); with this flag the snapshots a turn resumes from hold that window too
for m in ("ink", "hink"): arm(f"{m}-w7", m, "the same, the drafter's window kept in the snapshots a follow-up resumes from", {**TRV, **DEPTH, **SFX, "draft-depth-stop": 0.25, "draft-suffix-max": 7, "checkpoint-draft-window": True}, COUPLED)
# stops of 0.4 and 0.6 came out level (199 and 197 tok/s; 7.0 and 5.5 drafts a step), so the one between them, with the model file read from the NVMe
arm("gem-r50", "gem", "coupled, up to 10 drafts drawn at temperature 2, going on while the drafter's confidence holds above 0.5, copied text; the file on the NVMe",
    {"model": "/mnt/fast/radiance-models/gemma4-12b/gemma4-12b-i8g.rad", **TRV, **DEPTH, **SFX, "draft-depth-stop": 0.5, "draft-suffix-max": 10, "num-speculative-tokens": 10}, COUPLED, {"RADIANCE_GEMMA4_QTEMP": "2.0"})
# beyond ~80K tokens Gemma's r50 is no faster than the served setup: a checked draft costs more there. Radiance can weigh each draft's chance against its price, both measured as it runs
# (--draft-depth-load; meant for five or more requests at once, here from one on)
arm("gem-l1", "gem", "as gem-r50, but how far to go is decided by what a draft is worth and costs, measured as it runs", {"model": "/mnt/fast/radiance-models/gemma4-12b/gemma4-12b-i8g.rad", **TRV, **DEPTH, **SFX,
    "draft-depth-stop": 0.5, "draft-depth-load": "on", "draft-depth-load-from": 1, "draft-depth-load-min": 1, "draft-suffix-max": 10, "num-speculative-tokens": 10}, COUPLED, {"RADIANCE_GEMMA4_QTEMP": "2.0"})
# ~240K tokens deep gem-l1 wrote 57 tok/s where the setup of 2026-12-12 wrote 65 (router-20261225, run-more): Radiance learns what a draft costs over ~2,000 steps, so after a jump from short conversations to a
# very long one it goes on drafting at the old price. gem-log writes every step's time, rows and confidences to the server's log (steps.py reads them); gem-tNN has fixed prices instead of learned ones, so that a draft is
# made while its chance is above NN%
L1 = {"model": "/mnt/fast/radiance-models/gemma4-12b/gemma4-12b-i8g.rad", **TRV, **DEPTH, **SFX, "draft-depth-stop": 0.5, "draft-depth-load": "on", "draft-depth-load-from": 1, "draft-depth-load-min": 1, "draft-suffix-max": 10,
      "num-speculative-tokens": 10}
arm("gem-log", "gem", "gem-l1 with every step written to the log", L1, COUPLED, {"RADIANCE_GEMMA4_QTEMP": "2.0", "RADIANCE_DEBUG_CONC_LOG": "/dev/stderr"})
# steps.py on that log: a guess costs 1.3 ms up to ~50K tokens and 5 ms from ~100K on, while the tokens a millisecond fall as much, so the chance at which a guess pays for itself hardly moves: about 0.3 at every length.
# Fixed prices then do (one to four requests at once): tokens a ms x (a checked token + a round) = 0.2 x 1.5 = 0.3. gem-t30-log is the same with the step log
T30 = {**L1, "draft-depth-load-calib": "static", "draft-depth-load-tok-ms": "0.2,0.35,0.4,0.5", "draft-depth-load-row-ms": "0.75,0.5,0.5,0.45", "draft-depth-load-round-ms": "0.75,1.0,1.1,1.2"}
arm("gem-t30", "gem", "as gem-l1, but with fixed prices: a guess is made while its chance is above 0.3", T30, COUPLED, {"RADIANCE_GEMMA4_QTEMP": "2.0"})
arm("gem-t30-log", "gem", "gem-t30 with every step written to the log", T30, COUPLED, {"RADIANCE_GEMMA4_QTEMP": "2.0", "RADIANCE_DEBUG_CONC_LOG": "/dev/stderr"})
