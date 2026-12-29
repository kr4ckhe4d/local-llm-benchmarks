#!/usr/bin/env python3
"""Muse Glimmer 1.5 Uncensored on Radiance: one server per setup, each timed on the same real coding turns.

    glimmer-sweep.py OUT ARM [ARM ...]      ARM names are in ARMS below; REPS=1,2,3 replays three sets of turns on one server;
                                            GREEDY=1 at temperature 0; TURNS=6 MAXTOK=800 takes six replies of
                                            up to 800 tokens from each conversation instead of three of up to 400

The turns are ../mistral5-nano/radiance/replay-bench.py's: saved agent-eval conversations on the 8 hardest tasks (NemoChonk's runs,
so Glimmer writes the next replies of someone else's sessions), sampled as the preset samples, effort high. Every arm starts from
the router's preset of 2026-12-20 (preset-20261220.yaml) and changes only what its line says. HOOKS=a.sh:b.sh runs checks on
each server after the replay (NO_REPLAY=1: instead of it), called as NAME PORT OUTDIR. The router must be off and is left off.
"""
import importlib.util, json, os, re, subprocess, sys, threading, time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent; REPO = HERE.parents[1]; M5 = HERE.parent / "mistral5-nano/radiance"
spec = importlib.util.spec_from_file_location("sweep", M5 / "speed-sweep.py"); sw = importlib.util.module_from_spec(spec); spec.loader.exec_module(sw)
sh, NAME = sw.sh, "radiance-glimmer-sweep"; sw.NAME = NAME  # the watchdog kills NAME
OLD, NEW = "stilldeadcode/radiance:2.9.0", "stilldeadcode/radiance:2.13.0"
FIXED = "radiance:glimmer-whole-runs"
R9700 = "1"  # its number in ROCm's order, for the one-card setups
BASE = HERE / "preset-20261220.yaml"  # the router's preset from 2026-12-20 to 24 (2.9.0), which every arm but cand starts from
DIR = "/mnt/fast/radiance-models/glimmer-uncensored"; HEADS = f"{DIR}/glimmer-unc-iq4r-v4-fast-heads.sidecar.rad"

TAG = "-t0" if os.environ.get("GREEDY") else "-deep" if os.environ.get("DEEP") else ""  # GREEDY=1: temperature 0, results in ARM-t0.json
LONG = ["--runs-dir", str(HERE.parent / "agent-eval/results/cascade3-30B-A3B-iq6r-think/runs"), "--start", "0.9"]  # DEEP=1: Cascade 3's sessions, far longer; ARM-deep.json
U2 = {"weight-sidecar": HEADS}  # fast-heads.recipe: the int8 output layer as before, and the drafter's copy of it at 2 bits (was bf16)
CPL, BLK, TRV = {"draft-coupling": "on"}, {"draft-verify": "block"}, {"draft-verify": "traversal"}
FIX, I8 = {"draft-window": "fixed"}, {"kv-cache-dtype": "i8"}
ARMS = {  # name: (image, changes to the model's entry; _env: container environment)
    "now": (OLD, {}), "eng": (NEW, {}), "eng-nochain": (NEW, {"_env": {"RADIANCE_AQL_CHAIN": "0"}}),
    "cpl": (NEW, CPL), "blk": (NEW, BLK), "trv": (NEW, TRV),
    "u2": (NEW, U2), "u2-cpl": (NEW, {**U2, **CPL}), "u2-blk": (NEW, {**U2, **BLK}), "u2-trv": (NEW, {**U2, **TRV}),
    "u2-blk-i8": (NEW, {**U2, **BLK, **I8}), "u2-blk-fix": (NEW, {**U2, **BLK, **FIX}), "u2-trv-fix": (NEW, {**U2, **TRV, **FIX}),
    "u2-blk-7": (NEW, {**U2, **BLK, "num-speculative-tokens": 7}), "u2-blk-7fix": (NEW, {**U2, **BLK, **FIX, "num-speculative-tokens": 7}),
    "u2-old": (OLD, U2),
}
# Second round: BEST names the verification that won the first one, and each arm changes one more thing on top of it
BEST = {**U2, **{"blk": BLK, "trv": TRV, "cpl": CPL}[os.environ.get("BEST", "blk")]}
NEAR = {"prefix-resume": "nearest"}
ARMS.update({
    "b": (NEW, BEST), "b-near": (NEW, {**BEST, **NEAR}), "b-i8": (NEW, {**BEST, **I8}), "b-seq1": (NEW, {**BEST, "max-num-seqs": 1}),
    "b-7": (NEW, {**BEST, "num-speculative-tokens": 7}), "b-hyb4": (NEW, {**BEST, "draft-hybrid-match": 4}), "b-nohyb": (NEW, {**BEST, "draft-hybrid": "off"}),
    "b-fix": (NEW, {**BEST, **FIX}), "b-depth": (NEW, {**U2, **TRV, **FIX, "draft-depth": "adaptive", "draft-depth-stop": 0.10}),
    "b-suffix": (NEW, {**U2, **TRV, **FIX, "draft-suffix": "on", "draft-suffix-max": 15, "draft-hybrid": "off"}),
    "prof-eng": (NEW, {"profile-ops": True}), "prof-b": (NEW, {**BEST, "profile-ops": True}),
})

# Third round: the drafter's own confidence decides how many of its 15 drafts a step checks (draft-depth: adaptive; the stop value is the
# product of its probabilities below which the rest is dropped), all with the 2-bit draft head and prefix-resume nearest
DEEP = lambda stop, how=TRV, **k: {**U2, **NEAR, **FIX, "draft-verify": how.get("draft-verify", "token"), "draft-coupling": "on", "draft-depth": "adaptive", "draft-depth-stop": stop, **k}  # noqa: E731
ARMS.update({
    "win-blk": (NEW, {**U2, **NEAR, **BLK}), "win-trv": (NEW, {**U2, **NEAR, **TRV}), "fix-blk": (NEW, {**U2, **NEAR, **BLK, **FIX}),
    "d10-trv": (NEW, DEEP(0.10)), "d05-trv": (NEW, DEEP(0.05)), "d02-trv": (NEW, DEEP(0.02)), "d05-tok": (NEW, DEEP(0.05, CPL)),
    "d05-trv-path": (NEW, DEEP(0.05, **{"draft-depth-stat": "path"})), "d05-trv-suf": (NEW, DEEP(0.05, **{"draft-suffix": "on", "draft-suffix-max": 15, "draft-hybrid": "off"})),
    "d05-trv-bf16": (NEW, {k: v for k, v in DEEP(0.05).items() if k != "weight-sidecar"}),
})

# Fourth round: copied text (draft-suffix) beside the confidence rule, and a more exact drafter
SUF = lambda stop, how=TRV, match=6, score=0.3, **k: DEEP(stop, how, **{"draft-suffix": "on", "draft-suffix-max": 15, "draft-suffix-min-match": match, "draft-suffix-min-score": score, "draft-hybrid": "off", **k})  # noqa: E731
I8D = {"model": f"{DIR}/test-draft-i8.rad", "weight-sidecar": f"{DIR}/test-draft-i8-heads.sidecar.rad"}  # draft-i8.recipe
ARMS.update({
    "s05-trv": (NEW, SUF(0.05)), "s05-tok": (NEW, SUF(0.05, CPL)), "s02-trv": (NEW, SUF(0.02)), "s05-m4": (NEW, SUF(0.05, match=4)), "s05-m10": (NEW, SUF(0.05, match=10)),
    "s05-lo": (NEW, SUF(0.05, score=0.1)), "s05-m4-lo": (NEW, SUF(0.05, match=4, score=0.1)), "s05-i8d": (NEW, SUF(0.05, **I8D)),
    "s05-bf16head": (NEW, {**SUF(0.05), "weight-sidecar": f"{DIR}/glimmer-unc-iq4r-v4-head-i8.sidecar.rad"}),
    "cand": (FIXED, {}), "cand-release": (NEW, {}),  # the router's preset since 2026-12-24 as it is; and the same on the release's own plugin
    "nd": (NEW, {**U2, "num-speculative-tokens": 0, "draft-window": None}),
})

# Fifth round: where does the candidate's higher KLD come from? The engine, the resume rule or the draft settings (HOOKS=check-hooks.sh CHECKS=kldq)
CAND = SUF(0.05, score=0.1)
ARMS.update({
    "now-near": (OLD, NEAR), "eng-near": (NEW, NEAR), "u2-near": (NEW, {**U2, **NEAR}),
    "cand-exact": (NEW, {**CAND, "prefix-resume": "exact"}), "cand-nochain": (NEW, {**CAND, "_env": {"RADIANCE_AQL_CHAIN": "0"}}),
    "nd-exact": (NEW, {**U2, "num-speculative-tokens": 0, "draft-window": None, "prefix-resume": "exact"}),
    "nd-near": (NEW, {**U2, **NEAR, "num-speculative-tokens": 0, "draft-window": None}),
    # FIXED (build-plugin.sh): 2.13.0 with Glimmer's MLP cut between the cards at whole trellis runs; the release cuts through one
    "eng-fixed": (FIXED, {}), "cand-fixed": (FIXED, CAND), "u2-blk-fixed": (FIXED, {**U2, **NEAR, **BLK}), "nd-fixed": (FIXED, {**U2, "num-speculative-tokens": 0, "draft-window": None}),
    # one card (the R9700) as on 2026-12-20, when the KLD was measured
    "one": (OLD, {"tp": 1, "tp-wire": None, "max-model-len": 131072, "prefix-cache-mib": 0, "_gpus": "R9700"}),
    "one-256k": (OLD, {"tp": 1, "tp-wire": None, "prefix-cache-mib": 0, "_gpus": "R9700"}),  # one card at the router's 256K window
    "now-128k": (OLD, {"max-model-len": 131072}), "now-nocache": (OLD, {"prefix-cache-mib": 0}), "now-vram": (OLD, {"vision-tower-placement": None, "max-model-len": 32768}),
    "one-new": (NEW, {"tp": 1, "tp-wire": None, "max-model-len": 131072, "prefix-cache-mib": 0, "_gpus": "R9700"}),
})


def run(name, out):
    port = sw.fresh_port(); image, change = ARMS[name]
    preset = yaml.safe_load((REPO / "benchmarks/glimmer-uncensored-radiance/preset-20261224.yaml" if name.startswith("cand") and not change else BASE).read_text())
    entry = next(iter(preset["models"].values())); entry.pop("router-image", None); entry.pop("aliases", None)
    entry.update(change); env = entry.pop("_env", {}); gpus = R9700 if entry.pop("_gpus", None) else "0,1"; entry = {k: v for k, v in entry.items() if v is not None}
    conf = {"server": {"host": "127.0.0.1", "port": port}, "memory": preset["memory"], "models": {"glimmer": entry}}
    y = out / f"{name}.yaml"; y.write_text(yaml.safe_dump(conf, sort_keys=False))
    grp = lambda g: sh("getent", "group", g).stdout.split(":")[2]  # noqa: E731
    print(f"== {name}: {image.split('/')[-1]}; {json.dumps({k: v.split('/')[-1] if isinstance(v, str) else v for k, v in change.items()}) if change else 'the preset as it is'}", flush=True)
    dirs = {str(Path(entry[k]).parent) for k in ("model", "weight-sidecar", "override-chat-template") if entry.get(k)}
    sh("docker", "run", "-d", "--name", NAME, "--network", "host", "--init", "--ulimit", "memlock=-1", "--device", "/dev/kfd",
       "--device", "/dev/dri", "--security-opt", "seccomp=unconfined", "--group-add", grp("render"), "--group-add", grp("video"),
       "-e", f"ROCR_VISIBLE_DEVICES={gpus}", *[x for k, v in env.items() for x in ("-e", f"{k}={v}")], *[x for d in dirs for x in ("-v", f"{d}:{d}:ro")],
       "-v", f"{y}:/etc/radiance/radiance.yaml:ro", image, "--config", "/etc/radiance/radiance.yaml")
    t0 = time.time(); ok = False
    while time.time() - t0 < 300:
        if sw.up(port): ok = True; break
        if not sh("docker", "ps", "-q", "-f", f"name={NAME}").stdout.strip(): break
        time.sleep(1)
    log = lambda: (lambda r: r.stdout + r.stderr)(sh("docker", "logs", NAME))  # noqa: E731
    (out / f"{name}.log").write_text(log())
    if not ok: print("   did not start:", *[l[:260] for l in log().splitlines() if l.startswith("E") or "radiance:" in l][-5:], sep="\n     ", flush=True)
    else:
        print(f"   up after {time.time() - t0:.0f} s; VRAM GiB {sw.vram()}; RAM locked {sw.mem_gib('Mlocked'):.1f} GiB", flush=True)
        for rep in [] if os.environ.get("NO_REPLAY") else [int(x) for x in os.environ.get("REPS", "1").split(",")]:
            r = sh(sys.executable, str(M5 / "replay-bench.py"), "--host", f"http://127.0.0.1:{port}", "--model", "glimmer", "--rep", str(rep),
                   "--effort", os.environ.get("EFFORT", "high"), "--turns", os.environ.get("TURNS", "3"), "--max-tokens", os.environ.get("MAXTOK", "400"), "--json", str(out / f"{name}{TAG}{f'-{rep}' if rep > 1 else ''}.json"), *{"-t0": ["--temperature", "0"], "-deep": LONG}.get(TAG, []))
            print("  ", r.stdout.strip() or r.stderr.strip()[-600:], flush=True)
        for hook in filter(None, os.environ.get("HOOKS", "").split(":")):
            r = sh(str(HERE / hook), name, str(port), str(out)); print("  ", hook, (r.stdout + r.stderr[-300:]).strip().replace("\n", "\n   "), flush=True)
        (out / f"{name}.log").write_text(log())
    sh("docker", "rm", "-f", NAME); time.sleep(2)


def main():
    out = Path(sys.argv[1]).resolve(); out.mkdir(parents=True, exist_ok=True); arms = sys.argv[2:]
    if not arms or set(arms) - set(ARMS): sys.exit(f"unknown setups {sorted(set(arms) - set(ARMS))}; known: {' '.join(ARMS)}")
    if sw.up(8090, "/health"): sys.exit("the router is running: stop it first")
    if any("radiance" in x for x in sh("docker", "ps", "--format", "{{.Image}}").stdout.split()): sys.exit("another Radiance container is running")
    stop = threading.Event(); threading.Thread(target=sw.watchdog, args=(stop,), daemon=True).start()
    try:
        for a in arms: run(a, out)
    finally: sh("docker", "rm", "-f", NAME); stop.set(); print("== done", time.strftime("%H:%M"), flush=True)


if __name__ == "__main__": main()
