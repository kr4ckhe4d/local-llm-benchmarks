#!/usr/bin/env python3
"""Qwen4-35B-A3B on Radiance: one server per setup, each timed on the same real coding turns.

    qwen4-sweep.py OUT ARM [ARM ...]        ARM names are in ARMS below; REPS=1,2,3 replays three sets of turns on one server;
                                            TURNS=6 MAXTOK=800 takes six replies of up to 800 tokens from each conversation
                                            instead of three of up to 400; OWN=1 replays Qwen4's own sessions (ARM-own.json),
                                            DEEP=1 the long ones of Cascade 3 (ARM-deep.json)

The turns are ../mistral5-nano/radiance/replay-bench.py's: saved agent-eval conversations on the 8 hardest tasks (by default NemoChonk's
runs, the ones NemoChonk and Glimmer were timed on), sampled as the preset samples, effort high. Every arm starts from the router's preset
(preset-20261224.yaml) and changes only what its line says. HOOKS=a.sh:b.sh runs checks on each server after the replay (NO_REPLAY=1:
instead of it), called as NAME PORT OUTDIR. The router must be off and is left off.
"""
import importlib.util, json, os, subprocess, sys, threading, time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent; REPO = HERE.parents[1]; M5 = HERE.parent / "mistral5-nano/radiance"; EVAL = HERE.parent / "agent-eval/results"
spec = importlib.util.spec_from_file_location("sweep", M5 / "speed-sweep.py"); sw = importlib.util.module_from_spec(spec); spec.loader.exec_module(sw)
sh, NAME = sw.sh, "radiance-qwen4-sweep"; sw.NAME = NAME  # the watchdog kills NAME
OLD, NEW = "stilldeadcode/radiance:2.9.0", "stilldeadcode/radiance:2.13.0"
BASE = HERE / "preset-20261224.yaml"  # the router's preset when this began (2.9.0)
FAST = "/mnt/fast/radiance-models/qwen4/qwen4-35b-a3b-iq6r-mtp-ple8.rad"
IQ8R = "/home/nipuna/radiance-models/iq8r/qwen4-35b-a3b-iq8r-df2.rad"
SETS = {"OWN": ("-own", ["--runs-dir", str(EVAL / "qwen4-35B-A3B-iq6r-think/runs")]),
        "DEEP": ("-deep", ["--runs-dir", str(EVAL / "cascade3-30B-A3B-iq6r-think/runs"), "--start", "0.9"])}
TAG, SET = next((v for k, v in SETS.items() if os.environ.get(k)), ("", []))
if os.environ.get("GREEDY"): TAG += "-t0"; SET = [*SET, "--temperature", "0"]

# 2.13.0 keeps the snapshots of the linear layers in RAM (checkpoint-dir is gone)
NEWER = {"checkpoint-dir": None, "checkpoint-slots": 128}
N = lambda **k: (NEW, {**NEWER, **{a.replace("_", "-") if not a.startswith("_") else a: v for a, v in k.items()}})  # noqa: E731
ARMS = {  # name: (image, changes to the model's entry; None takes a line out; _env: container environment, _headroom: card-headroom-mib, _lib: kernel library)
    "now": (OLD, {}), "eng": N(),
    "eng-tok": N(draft_verify="token"), "eng-prof": N(profile_ops=True), "now-prof": (OLD, {"profile-ops": True}),
    "eng-nd": N(num_speculative_tokens=0), "eng-near": N(prefix_resume="nearest"),
    # the drafter of the other file (DFlash2: seven drafts in one pass), on the 8-bit model
    "iq8-now": (OLD, {"model": IQ8R, "host-pool-mib": 11264, "num-speculative-tokens": 7, "draft-coupling": "on", "draft-depth": None, "draft-depth-load": None}),
    "iq8-df": N(model=IQ8R, host_pool_mib=14336, num_speculative_tokens=7, draft_coupling="on", draft_depth=None, draft_depth_load=None),
}
# First round: how sure the drafter has to be to go on (draft-depth-stop, 0.85 unless set), and how far it may go
STOP = lambda s, n=6, **k: N(num_speculative_tokens=n, draft_depth_stop=s, **k)  # noqa: E731
ARMS.update({**{f"s{int(100 * s):02d}": STOP(s) for s in (0.60, 0.45, 0.30, 0.15)}, **{f"s{int(100 * s):02d}-8": STOP(s, 8) for s in (0.60, 0.45, 0.30, 0.15)}})

# Second round: DFlash2 drafters on the 6-bit file (add-drafter.py, then rad-convert --replace-draft), one pass for up to seven drafts
RADS = "/mnt/fast/radiance-models/qwen4-drafters"; DF = {"base": f"{RADS}/iq6r-df-base.rad", "agent": f"{RADS}/iq6r-df-agent.rad", "quant": f"{RADS}/iq6r-df-quant.rad", "mix": f"{RADS}/iq6r-df-mix.rad"}
BLOCK = lambda who, stop=None, **k: N(model=DF[who], num_speculative_tokens=7, draft_coupling="on", **{**({"draft_depth": None, "draft_depth_load": None} if stop is None  # noqa: E731
                                      else {"draft_depth": "adaptive", "draft_depth_load": None, "draft_depth_stop": stop, "draft_verify": "traversal"}), **k})
SUF = dict(draft_suffix="on", draft_suffix_max=7, draft_suffix_min_score=0.1, draft_hybrid="off")
ARMS.update({**{f"df-{w}": BLOCK(w) for w in DF}, **{f"df-{w}-{int(100 * s):02d}": BLOCK(w, s) for w in DF for s in (0.05, 0.10, 0.20, 0.35, 0.50)},
             **{f"df-{w}-{int(100 * s):02d}-suf": BLOCK(w, s, **SUF) for w in DF for s in (0.05, 0.10, 0.20, 0.35, 0.50)}})

# Third round: where the time goes. log8 drafts eight tokens every step and writes down how sure the drafter was of each and how many were right
# (depth-sim.py works out from that what any stopping rule would give); load1 uses the engine's own cost rule for one conversation too (it starts
# at five); fit leaves room for every expert in VRAM (a 48K window, so only to see what the reads from RAM cost); i8 stores the KV at 8 bits
ARMS.update({"log8": STOP(0.001, 8, draft_verify="token", _env={"RADIANCE_DEBUG_CONC_LOG": "{out}/log8.steps"}),
             "load1": N(draft_depth_load_from=1), "load1-8": N(draft_depth_load_from=1, num_speculative_tokens=8), "load1-8t": N(draft_depth_load_from=1, num_speculative_tokens=8, draft_verify="token"),
             "fit": N(max_model_len=49152, max_num_seqs=1), "i8": N(kv_cache_dtype="i8"), "suf": N(**{**SUF, "num_speculative_tokens": 6}), "nohyb": N(draft_hybrid="off"),
             "lag0": N(draft_depth_lag=0)})
# DFlash2 again on 2.9.0: that release draws the seven guesses at the sharpness its author tuned (Q at temperature 0.6), 2.10.0 and later at the request's
BLOCK29 = lambda who: (OLD, {"model": DF[who], "num-speculative-tokens": 7, "draft-coupling": "on", "draft-depth": None, "draft-depth-load": None})  # noqa: E731
ARMS.update({f"df-{w}-old": BLOCK29(w) for w in DF}); ARMS.update({f"s{int(100 * s):02d}-{n}": STOP(s, n) for s in (0.85, 0.70) for n in (8, 10, 12, 15)})

# Fourth round: how sharply the model's own drafter draws its guesses (Q's temperature, RADIANCE_MTP_Q_TEMP in the test image: build-plugin.sh and
# mtp-q-temp.patch; 1.0 is what every release does). Twelve drafts on every step, logged for depth-sim.py like log8
TEST = "radiance:qwen4-draft"; Q = lambda t, **k: (TEST, {**N(**k)[1], "_env": {"RADIANCE_MTP_Q_TEMP": str(t), **k.get("_env", {})}})  # noqa: E731
ARMS.update({f"q{int(100 * t):03d}-log": Q(t, num_speculative_tokens=12, draft_depth_stop=0.001, draft_verify="token", _env={"RADIANCE_DEBUG_CONC_LOG": "{out}/q%03d.steps" % int(100 * t)})
             for t in (1.5, 1.25, 1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4)})

# Fifth round, step time: every one of these writes the same text as eng (same engine, same draws), so a pass-by-pass difference is the setting's
ARMS.update({"ram": N(ngram_placement="ram"), "noprefetch": N(weight_prefetch="off"), "slots40": N(checkpoint_slots=40), "nopc": N(prefix_cache_mib=0), "one": N(max_num_seqs=1),
             "same": (TEST, N()[1]), "q100": Q(1.0)})
NODRAFT = {"num-speculative-tokens": 0, "draft-window": None, "draft-depth": None, "draft-depth-load": None, "draft-coupling": None}
ARMS.update({"now-nd": (OLD, NODRAFT), "eng-nd": (NEW, {**NEWER, **NODRAFT})})
# A timeline of card 0: when each kernel of every pass ran (RADIANCE_AQL_STAMP: a completion signal a kernel, no waits); timeline.py reads it
STAMP = lambda n, k=1: {"RADIANCE_AQL_STAMP": str(k), "RADIANCE_AQL_STAMP_OUT": "{out}/%s.stamps" % n}  # noqa: E731
ARMS.update({"now-st": (OLD, {"_env": STAMP("now")}), "eng-st": N(_env=STAMP("eng")), "nohyb-st": N(draft_hybrid="off", _env=STAMP("nohyb"))})
# The table of word embeddings: 485 MiB a card, by default in RAM and read over the link by the main model once a step and by the drafter once a guess
ARMS.update({"emb": N(embedding_placement="vram"), "emb-nohyb": N(embedding_placement="vram", draft_hybrid="off"), "emb-now": (OLD, {"embedding-placement": "vram"}),
             "emb-nohyb-i8": N(embedding_placement="vram", draft_hybrid="off", kv_cache_dtype="i8"),
             **{f"best{n}": N(embedding_placement="vram", draft_hybrid="off", num_speculative_tokens=n) for n in (6, 8, 10, 12)}})
# Kernels without a "chained" form make the card wait for the one before to finish, twice (4 us of nothing and a cold start behind it). 2.13.0 runs two sorts of
# them in every layer; lg swaps the int8 matrix kernel of the recurrent layers for its chained elder, la turns on the chained decode attention, lb both
# (LIB is gone since the test: patch-libr4d.py writes libr4d-gemm.so, with --attention libr4d-both.so; qwen4exp_fp8-deep.so is the plugin in radiance:qwen4-deep-chains)
LIB = "/mnt/fast/qwen4-build/lib"; GQ = {"R4D_ATTN_GQ_CHAIN": "1"}
ARMS.update({"lg": N(draft_hybrid="off", _lib=f"{LIB}/libr4d-gemm.so"), "la": N(draft_hybrid="off", _lib=f"{LIB}/libr4d-attn.so", _env=GQ), "lb": N(draft_hybrid="off", _lib=f"{LIB}/libr4d-both.so", _env=GQ),
             "lb-st": N(draft_hybrid="off", _lib=f"{LIB}/libr4d-both.so", _env={**GQ, **STAMP("lb")})})
# Longer chains of drafts on the edited library, with the copying from earlier text off: up to 8, 10, 12 or 15, and a chain that stops later (at 0.75 or 0.80)
LB = lambda **k: N(draft_hybrid="off", _lib=f"{LIB}/libr4d-both.so", **{**k, "_env": {**GQ, **k.get("_env", {})}})  # noqa: E731
ARMS.update({f"lb{n}": LB(num_speculative_tokens=n) for n in (8, 10, 12, 15)}); ARMS.update({f"lb12-s{int(100 * s)}": LB(num_speculative_tokens=12, draft_depth_stop=s) for s in (0.75, 0.80, 0.90)})
# Longer chains with fewer sessions, on the guess that a pass of more than 32 rows loses the chained kernels
ARMS.update({f"lb{n}-q{q}": LB(num_speculative_tokens=n, max_num_seqs=q) for n, q in ((6, 2), (7, 4), (9, 3), (10, 2), (12, 2), (15, 2))})
# That guess was wrong: with two sessions the steps are as slow as with four. It is the length allowed that costs 0.4 ms a step; the card's timeline for it
ARMS.update({f"lb{n}-st": LB(num_speculative_tokens=n, _env=STAMP(f"lb{n}")) for n in (7, 8, 12)})
# (lb8-st: above 7 drafts, 8 rows a session, the recurrent layers lose the kernel that does their convolution and update in one, gdn_conv_recurrent_update, q_len <= 8)
# Follow-ups: where they resume (exact: only at a 2,048-token boundary; nearest: at the last snapshot, which is near the prompt's end), and reading in wider steps
ARMS.update({"lb7": LB(num_speculative_tokens=7), "lb7-near": LB(num_speculative_tokens=7, prefix_resume="nearest"), "lb7-near64": LB(num_speculative_tokens=7, prefix_resume="nearest", prefill_tail_64="true"),
             "lb7-near-span": LB(num_speculative_tokens=7, prefix_resume="nearest", max_num_batched_tokens=8192, prefill_span=4),
             "lb7-near-span0": LB(num_speculative_tokens=7, prefix_resume="nearest", max_num_batched_tokens=8192, prefill_span=4, prefill_span_min=0),
             "lb7-near-span-off": LB(num_speculative_tokens=7, prefix_resume="nearest", max_num_batched_tokens=8192, prefill_span=4, prefill_span_min=0, prefill_tail_snapshot="off")})
# The same with only the matrix kernel's edit (lg...), and with the library as released (st...)
LG = lambda **k: N(draft_hybrid="off", _lib=f"{LIB}/libr4d-gemm.so", **k)  # noqa: E731
ST = lambda **k: N(draft_hybrid="off", **k)  # noqa: E731
ARMS.update({f"{w}{n}-q{q}": f(num_speculative_tokens=n, max_num_seqs=q) for w, f in (("lg", LG), ("st", ST)) for n, q in ((6, 2), (9, 3), (10, 2), (12, 2), (15, 2))})
# The candidates: up to 7 drafts (the longest chain on the fast kernels), a follow-up resumes at the last snapshot; lg7 with the matrix kernel's edit, st7 with 2.13.0 as released
ARMS.update({"lg7": LG(num_speculative_tokens=7, prefix_resume="nearest"), "st7": ST(num_speculative_tokens=7, prefix_resume="nearest"), "lb7n": LB(num_speculative_tokens=7, prefix_resume="nearest")})
# Deeper chains whose short steps keep the combined recurrent kernel: a plugin built with deep-chain.patch (build-image.sh); only a step of more than 7 drafts takes the two slower ones
DEEP_SO = "/mnt/fast/qwen4-build/lib/qwen4exp_fp8-deep.so:/opt/radiance/share/radiance/architectures/qwen4exp_fp8.so:ro"
DG = lambda **k: LG(prefix_resume="nearest", _mount=[DEEP_SO], **k)  # noqa: E731
ARMS.update({f"dg{n}": DG(num_speculative_tokens=n) for n in (7, 8, 10, 12, 15)})
# The same with the stop decided before each draft instead of one draft late (lag 0), and at a lower stop, where the simulation puts its best
ARMS.update({"dg12-lag0": DG(num_speculative_tokens=12, draft_depth_lag=0), "dg12-lag0-s70": DG(num_speculative_tokens=12, draft_depth_lag=0, draft_depth_stop=0.7)})
# fifteen drafts on every step, logged for depth-sim.py
ARMS["dg15-log"] = DG(num_speculative_tokens=15, draft_depth_stop=0.001, draft_verify="token", _env={"RADIANCE_DEBUG_CONC_LOG": "{out}/dg15.steps"})
# The candidate with the experts and matrices of a newer build of this model (StillDeadcode's IQR-V4 at 5 or 4 bits an expert weight, 6 here; take-weights.py)
V4 = lambda bits: f"/mnt/fast/radiance-models/qwen4-v4/qwen4-35b-a3b-iq{bits}r-v4-mtp.rad"  # noqa: E731
ARMS.update({f"v{b}": DG(num_speculative_tokens=15, model=V4(b)) for b in (4, 5)})
# The candidate with the cards' exchanges packed to 8 bits when they are large (reading long prompts)
ARMS["dg15-w6"] = DG(num_speculative_tokens=15, tp_wire="wht6")
# Which kernel each operation gets, for the two row limits (start only: NO_REPLAY=1)
ARMS.update({f"lb{n}-sel{q}": LB(num_speculative_tokens=n, max_num_seqs=q, debug_selection="true") for n, q in ((6, 4), (8, 4), (12, 2))})
# The same two with the host's side: when each of the engine's threads hands a card work, waits for one or sleeps (hosttrace.c)
HOOK = lambda n: {"_mount": ["/mnt/fast/qwen4-build/hook/hosttrace.so:/hosttrace.so:ro"], "env": {"LD_PRELOAD": "/hosttrace.so", "HOSTTRACE_OUT": "{out}/%s.host" % n}}  # noqa: E731
ARMS.update({"lb-ht": N(draft_hybrid="off", _lib=f"{LIB}/libr4d-both.so", _env={**GQ, **STAMP("lb-ht"), **HOOK("lb-ht")["env"]}, _mount=HOOK("")["_mount"]),
             "now-ht": (OLD, {"_env": {**STAMP("now-ht"), **HOOK("now-ht")["env"]}, "_mount": HOOK("")["_mount"]})})
# Where a step's time goes on the host: the engine's own phase timer (a line every 128 steps at debug level) and its issue and staging counters
CLOCK = {"RADIANCE_LOG": "debug", "RADIANCE_DEBUG_ISSUE": "1", "RADIANCE_DEBUG_STAGE": "1"}
ARMS.update({"now-t": (OLD, {"_env": CLOCK}), "eng-t": N(_env=CLOCK), "now-ph": (OLD, {"_env": {"RADIANCE_LOG": "debug"}}), "eng-ph": N(_env={"RADIANCE_LOG": "debug"})})
# the same setup under a second name, to run it twice in one sweep and see whether the replies repeat
ARMS.update({f"{n}-b": ARMS[n] for n in ("nohyb", "la", "lg", "lb")})


def run(name, out):
    port = sw.fresh_port(); image, change = ARMS[name]
    preset = yaml.safe_load(BASE.read_text())
    entry = {k: {True: "on", False: "off"}[v] if isinstance(v, bool) else v for k, v in next(iter(preset["models"].values())).items()}
    if Path(FAST).exists(): entry["model"] = FAST      # the same file on the NVMe drive: 5 s to load, 57 from the SATA one
    entry.pop("aliases", None); entry.update(change)
    env = {**{k: str(v) for k, v in preset.get("router-env", {}).items()}, **{k: v.format(out=out) for k, v in (entry.pop("_env", None) or {}).items()}}
    for v in env.values():  # files the server writes are made here, so that they can be read afterwards
        if v.startswith(str(out) + "/"): Path(v).unlink(missing_ok=True); Path(v).touch(); Path(v).chmod(0o666)
    lib = entry.pop("_lib", None)  # a kernel library in place of the image's own
    extra = entry.pop("_mount", None) or []  # other files for the container
    mem = {**preset["memory"], **({"card-headroom-mib": entry.pop("_headroom")} if "_headroom" in entry else {})}
    entry = {k: v for k, v in entry.items() if v is not None}
    conf = {"server": {"host": "127.0.0.1", "port": port}, "memory": mem, "models": {"qwen4": entry}}
    y = out / f"{name}.yaml"; y.write_text(yaml.safe_dump(conf, sort_keys=False))
    grp = lambda g: sh("getent", "group", g).stdout.split(":")[2]  # noqa: E731
    print(f"== {name}: {image.split('/')[-1]}; {json.dumps({k: v.split('/')[-1] if isinstance(v, str) else v for k, v in change.items()}) if change else 'the preset as it is'}", flush=True)
    dirs = {str(Path(entry[k]).parent) for k in ("model", "weight-sidecar") if entry.get(k)}
    rw = {"/mnt/fast/radiance-ngram", *([entry["checkpoint-dir"]] if entry.get("checkpoint-dir") else []), *([str(out)] if entry.get("expert-stats") or str(out) in str(env) else [])}
    sh("docker", "run", "-d", "--name", NAME, "--network", "host", "--init", "--ulimit", "memlock=-1", "--device", "/dev/kfd",
       "--device", "/dev/dri", "--security-opt", "seccomp=unconfined", "--group-add", grp("render"), "--group-add", grp("video"),
       "-e", f"ROCR_VISIBLE_DEVICES={'1' if entry.get('tp') == 1 else '0,1'}", *[x for k, v in env.items() for x in ("-e", f"{k}={v}")],
       *[x for d in dirs for x in ("-v", f"{d}:{d}:ro")], *[x for d in rw for x in ("-v", f"{d}:{d}:rw")],
       *(["-v", f"{lib}:/opt/radiance/share/radiance/kernels/libr4d.so:ro"] if lib else []), *[x for m in extra for x in ("-v", m)], "-v", f"{y}:/etc/radiance/radiance.yaml:ro", image, "--config", "/etc/radiance/radiance.yaml")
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
            r = sh(sys.executable, str(M5 / "replay-bench.py"), "--host", f"http://127.0.0.1:{port}", "--model", "qwen4", "--rep", str(rep),
                   "--effort", os.environ.get("EFFORT", "high"), "--turns", os.environ.get("TURNS", "3"), "--max-tokens", os.environ.get("MAXTOK", "400"),
                   "--json", str(out / f"{name}{TAG}{f'-{rep}' if rep > 1 else ''}.json"), *SET, *(["--reads"] if os.environ.get("READS") else []))
            print("  ", r.stdout.strip() or r.stderr.strip()[-600:], flush=True)
        for hook in filter(None, os.environ.get("HOOKS", "").split(":")):
            r = sh(str(HERE / hook), name, str(port), str(out)); print("  ", hook, (r.stdout + r.stderr[-300:]).strip().replace("\n", "\n   "), flush=True)
        (out / f"{name}.log").write_text(log())
        try: (out / f"{name}-stats.json").write_bytes(sw.urllib.request.urlopen(f"http://127.0.0.1:{port}/stats", timeout=10).read())
        except Exception: pass
    sh("docker", "rm", "-f", NAME); time.sleep(2)


def main():
    out = Path(sys.argv[1]).resolve(); out.mkdir(parents=True, exist_ok=True); out.chmod(0o777); arms = sys.argv[2:]
    if not arms or set(arms) - set(ARMS): sys.exit(f"unknown setups {sorted(set(arms) - set(ARMS))}; known: {' '.join(ARMS)}")
    if sw.up(8090, "/health"): sys.exit("the router is running: stop it first")
    if any("radiance" in x for x in sh("docker", "ps", "--format", "{{.Image}}").stdout.split()): sys.exit("another Radiance container is running")
    stop = threading.Event(); threading.Thread(target=sw.watchdog, args=(stop,), daemon=True).start()
    try:
        for a in arms: run(a, out)
    finally: sh("docker", "rm", "-f", NAME); stop.set(); print("== done", time.strftime("%H:%M"), flush=True)


if __name__ == "__main__": main()
