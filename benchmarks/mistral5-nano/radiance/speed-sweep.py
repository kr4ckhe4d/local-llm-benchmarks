#!/usr/bin/env python3
"""NemoChonk Nano on Radiance: one server per setup, each timed on real coding turns (replay-bench.py).

    speed-sweep.py OUT ARM [ARM ...]        ARM names are in ARMS below. Repeating a name replays the next of the
                                            three saved runs of each task; NAME@2 picks the second, and
                                            REPS=1,2,3 replays all three on one server

Every arm starts from the router's own preset (radiance/mistral5-nano-iq8r.yaml, 256K window) and changes only what its
line says. HOOKS=a.sh:b.sh runs checks on each server after the replay (NO_REPLAY=1: instead of it). It never touches the
router: it refuses to start while the router or another Radiance container is up, and leaves the router off. A watchdog
kills the container if free RAM falls under 4 GiB.
"""
import json, os, re, subprocess, sys, threading, time, urllib.request
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent; REPO = HERE.parents[2]; NAME = "radiance-m5-sweep"
FORK, STOCK = "radiance:80d85ae191e2", "stilldeadcode/radiance:2.13.0"  # FORK and RAD8 were deleted on 2026-12-24: their setups no longer run
RAD8 = "/mnt/fast/models/mistral5-nano-rad/nemochonk-nano-iq8r-head.rad"
RAD3S = "/mnt/fast/models/mistral5-nano-iq3r-s/nemochonk-nano-iq3r-s-mtp.rad"
RAD8V2 = "/mnt/fast/models/mistral5-nano-rad/nemochonk-nano-iq8r-g128.rad"  # convert.sh: the release again, 2.13.0's own recipe
RAD6D2 = "/mnt/fast/models/mistral5-nano-rad/nemochonk-nano-iq6r-d2.rad"  # 6-bit main layers (nemochonk-nano-iq6r-d2.recipe); deleted after the test
VOCAB = "/mnt/fast/models/mistral5-nano-rad/draft-vocab.txt"  # the word lists were deleted after the tests: draft-vocab-rank.py makes them again

PCB = {"per-card-budget": "on"}
LIST = {"plugin-options": {"mistrallarge5": {"draft-vocab": VOCAB}}}
COUPLED = {**PCB, **LIST, "draft-coupling": "on", "draft-verify": "traversal"}
ADAPT = {**COUPLED, "num-speculative-tokens": 3, "draft-depth": "adaptive", "draft-depth-max": 3, "draft-depth-min": 1,
         "draft-depth-stop": 0.45}
SUFFIX = {**ADAPT, "draft-suffix": "on", "draft-suffix-max": 5, "draft-hybrid": "off"}
RESUME = {"prefix-resume": "nearest", "checkpoint-slots": 128, "checkpoint-dtype": "bf16"}
FP8 = {"kv-cache-dtype": "fp8"}
ARMS = {  # name: (image, container file, changes to the model's entry)
    "now": (FORK, RAD8, {}),
    "stock": (STOCK, RAD8, {}),
    "stock-pcb": (STOCK, RAD8, PCB),
    "list": (STOCK, RAD8, {**PCB, **LIST}),
    "coupled2": (STOCK, RAD8, COUPLED),
    "coupled3": (STOCK, RAD8, {**COUPLED, "num-speculative-tokens": 3}),
    "adapt3": (STOCK, RAD8, ADAPT),
    "adapt4": (STOCK, RAD8, {**ADAPT, "num-speculative-tokens": 4, "draft-depth-max": 4}),
    "suffix": (STOCK, RAD8, SUFFIX),
    "suffix-fp8": (STOCK, RAD8, {**SUFFIX, **FP8}),
    "suffix-fp8-resume": (STOCK, RAD8, {**SUFFIX, **FP8, **RESUME}),
}
# BEST is the drafting setup that won the first round; the second round changes the cache, the split and the placement
BEST = {"adapt3": ADAPT, "suffix": SUFFIX, "coupled2": COUPLED, "list": {**PCB, **LIST}}[os.environ.get("BEST", "suffix")]
BASE2 = {**BEST, **FP8}
STATS = HERE / "run-20261223-speed/xstats/expert-stats.json"
OWN = {"plugin-options": {"mistrallarge5": {"draft-vocab": VOCAB.replace("draft-vocab.txt", "draft-vocab-strict.txt")}}}
AUTH = {"num-speculative-tokens": 7, "draft-depth-max": 7, "draft-depth-stop": 0.90, "draft-depth-lag": 1, "draft-suffix": "off",
        "draft-hybrid": "on"}
NOMTP = {"num-speculative-tokens": 0}
FAST = {**BASE2, **OWN, "prefix-resume": "nearest", "checkpoint-slots": 128}


def balanced(first, aim, busy):
    """FAST with our plugin: the 9070 XT serves `first` experts a layer that bring `aim` of the work, `busy` of them busy ones"""
    opts = {**OWN["plugin-options"]["mistrallarge5"], "expert-balance": aim, "expert-balance-busy": busy}
    return {**FAST, "expert-split": f"{first},{512 - first}", "expert-profile": str(STATS.parent / "profile-13tasks.json"),
            "plugin-options": {"mistrallarge5": opts}, "_plugins": "/mnt/fast/mistral5-build/home"}


BAL_A, BAL_F, BAL_N = (112, 128, 144, 160, 176, 192), (0.40, 0.44, 0.47, 0.50, 0.53), (64, 72, 80, 87, 100, 112)
ARMS.update({
    "kld-now": (FORK, RAD8, NOMTP), "kld-stock": (STOCK, RAD8, {**PCB, **NOMTP}),
    "kld-fp8": (STOCK, RAD8, {**PCB, **FP8, **NOMTP}), "kld-s": (STOCK, RAD3S, {**PCB, **FP8, **NOMTP}),
    "b-fp8": (STOCK, RAD8, BASE2),
    "b-fp8-resume": (STOCK, RAD8, {**BASE2, **RESUME}),
    **{f"b-fp8-{a}": (STOCK, RAD8, {**BASE2, "expert-split": f"{a},{512 - a}"}) for a in (112, 128, 144, 176, 192)},
    "b-stats": (STOCK, RAD8, {**BASE2, "expert-stats": str(STATS)}),
    "b-profile": (STOCK, RAD8, {**BASE2, "expert-profile": str(STATS)}),
    "b-pin": (STOCK, RAD8, {**BASE2, "expert-profile": str(STATS), "expert-pin-top": 0.4}),
    **{f"o-{r // 1024}k": (STOCK, RAD8, {**BASE2, "plugin-options": {"mistrallarge5": {
        "draft-vocab": VOCAB.replace("draft-vocab.txt", "draft-vocab-strict.txt"), "draft-vocab-rows": r}}}) for r in (16384, 32768, 49152)},
    "o-bf16": (STOCK, RAD8, {**BEST, **OWN}), "o-48k-resume": (STOCK, RAD8, {**BASE2, **OWN, **RESUME}),
    "o-resume256": (STOCK, RAD8, {**BASE2, **OWN, **RESUME, "checkpoint-slots": 96, "checkpoint-interval": 1024}),
    "fast": (STOCK, RAD8, {**BASE2, **OWN, "prefix-resume": "nearest", "checkpoint-slots": 128}),
    "fast-bf16": (STOCK, RAD8, {**BASE2, **OWN, "prefix-resume": "nearest", "checkpoint-slots": 128, "kv-cache-dtype": "bf16"}),
    # expert-balance: our plugin build (build-plugin.sh) shares the experts out by use, from a ranking recorded on other tasks
    "stats13": (STOCK, RAD8, {**FAST, "expert-stats": str(STATS)}),
    "p-only": (STOCK, RAD8, {**FAST, "expert-profile": str(STATS.parent / "profile-13tasks.json")}),
    **{f"bal{a}-{int(f * 100)}-{n}": (STOCK, RAD8, balanced(a, f, n)) for a in BAL_A for f in BAL_F for n in BAL_N},
    **{f"kld-bal{a}-{int(f * 100)}-{n}": (STOCK, RAD8, {**{k: v for k, v in balanced(a, f, n).items() if not k.startswith("draft-")}, **NOMTP})
       for a in BAL_A for f in BAL_F for n in BAL_N},
    # the file converted again (convert.sh): no layer of the trunk or the drafting layer left at bf16; -q2 drafts with its 2-bit head
    "v2": (STOCK, RAD8V2, FAST), "v2-q2": (STOCK, RAD8V2, {**FAST, "plugin-options": {}}),
    "v2-176": (STOCK, RAD8V2, {**FAST, "expert-split": "176,336"}), "v2-144": (STOCK, RAD8V2, {**FAST, "expert-split": "144,368"}),
    "v2-bal": (STOCK, RAD8V2, balanced(160, 0.5, 100)), "prof-v2": (STOCK, RAD8V2, {**FAST, "profile-ops": True}),
    "kld-v2": (STOCK, RAD8V2, {**PCB, **FP8, **NOMTP}),
    # 6-bit main layers and the drafting layer's experts at 2 bits
    "u6": (STOCK, RAD6D2, FAST), "u6-q2": (STOCK, RAD6D2, {**FAST, "plugin-options": {}}), "u6-176": (STOCK, RAD6D2, {**FAST, "expert-split": "176,336"}),
    "u6-144": (STOCK, RAD6D2, {**FAST, "expert-split": "144,368"}), "prof-u6": (STOCK, RAD6D2, {**FAST, "profile-ops": True}),
    "kld-u6": (STOCK, RAD6D2, {**PCB, **FP8, **NOMTP}),
    "prof": (STOCK, RAD8, {**FAST, "profile-ops": True}),
    "prof3bit": (STOCK, RAD3S, {**FAST, "expert-split": "144,368", "profile-ops": True}),
    "prof-bal": (STOCK, RAD8, {**balanced(160, 0.5, 87), "profile-ops": True}),
    "fast3bit": (STOCK, RAD3S, {**BASE2, **OWN, "prefix-resume": "nearest", "checkpoint-slots": 128, "expert-split": "144,368"}),
    "fast-batch4k": (STOCK, RAD8, {**BASE2, **OWN, "prefix-resume": "nearest", "checkpoint-slots": 128,
                                   "max-num-batched-tokens": 4096, "prefill-span": 2, "prefill-span-pass": "step"}),
    # the authors' own drafting settings for this model (StillDeadcode/mistral-5-nano-iq8r-rtn: 7 deep, stop at 0.90), and between
    "au7": (STOCK, RAD8, {**BASE2, **OWN, **AUTH}),
    "au7-s70": (STOCK, RAD8, {**BASE2, **OWN, **AUTH, "draft-depth-stop": 0.70}),
    "au7-s45": (STOCK, RAD8, {**BASE2, **OWN, **AUTH, "draft-depth-stop": 0.45}),
    "x-suf10": (STOCK, RAD8, {**BASE2, **OWN, "draft-suffix-max": 10}),
    "x-suf10m4": (STOCK, RAD8, {**BASE2, **OWN, "draft-suffix-max": 10, "draft-suffix-min-match": 4}),
    "x-deep4": (STOCK, RAD8, {**BASE2, **OWN, "num-speculative-tokens": 4, "draft-depth-max": 4}),
    **{f"so-{a}": (STOCK, RAD3S, {**BASE2, **OWN, "expert-split": f"{a},{512 - a}"}) for a in (112, 128, 144, 160)},
    "b-seq1": (STOCK, RAD8, {**BASE2, "max-num-seqs": 1}),
    **{f"s-{a}": (STOCK, RAD3S, {**BASE2, "expert-split": f"{a},{512 - a}"}) for a in (112, 128, 144, 160)},
})


def sh(*c, **k): return subprocess.run(c, capture_output=True, text=True, **k)


def mem_gib(key): return int(re.search(rf"^{key}:\s+(\d+)", Path("/proc/meminfo").read_text(), re.M)[1]) / 1048576


def vram():
    o = []
    for d in sorted(Path("/sys/class/drm").glob("card?/device")):
        if (d / "mem_info_vram_total").exists() and int((d / "mem_info_vram_total").read_text()) > 8e9:
            o.append(f"{d.resolve().name[5:7]}:{int((d / 'mem_info_vram_used').read_text()) / 2**30:.1f}")
    return " ".join(o)


def up(port, path="/v1/models"):
    try: return urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=2).status == 200
    except Exception: return False


def fresh_port():
    """A port with no socket in any state: 2.13.0 cannot bind one whose connections closed under a minute ago (TIME-WAIT)."""
    used = {int(l.split()[1].rsplit(":", 1)[1], 16) for f in ("/proc/net/tcp", "/proc/net/tcp6") for l in Path(f).read_text().splitlines()[1:]}
    return next(p for p in range(8061, 8080) if p not in used)


def watchdog(stop):
    while not stop.wait(0.5):
        if mem_gib("MemAvailable") < 4:
            print("free RAM under 4 GiB, killing the server", flush=True); sh("docker", "kill", NAME)


def run(name, out, n):
    PORT = fresh_port()
    image, rad, change = ARMS[name]; tag = f"{name}-{n}" if n > 1 else name
    preset = yaml.safe_load((REPO / "radiance/mistral5-nano-iq8r.yaml").read_text())
    entry = next(iter(preset["models"].values())); entry.pop("router-image", None)
    entry.update(change); entry["model"] = rad; plugins = entry.pop("_plugins", None)
    conf = {"server": {"host": "127.0.0.1", "port": PORT}, "memory": preset["memory"], "models": {"mistral5": entry}}
    y = out / f"{tag}.yaml"; y.write_text(yaml.safe_dump(conf, sort_keys=False))
    grp = lambda g: sh("getent", "group", g).stdout.split(":")[2]  # noqa: E731
    print(f"== {tag}: {image.split('/')[-1]}, {Path(rad).name}, {json.dumps(change) if change else 'the preset as it is'}", flush=True)
    dirs = {str(Path(rad).parent), str(Path(VOCAB).parent)}; STATS.parent.mkdir(exist_ok=True); STATS.parent.chmod(0o777)
    sh("docker", "run", "-d", "--name", NAME, "--network", "host", "--init", "--ulimit", "memlock=-1", "--device", "/dev/kfd",
       "--device", "/dev/dri", "--security-opt", "seccomp=unconfined", "--group-add", grp("render"), "--group-add", grp("video"),
       "-e", "ROCR_VISIBLE_DEVICES=0,1", *[x for d in dirs for x in ("-v", f"{d}:{d}:ro")], "-v", f"{STATS.parent}:{STATS.parent}:rw",
       *(["-v", f"{plugins}:/plugins:ro", "-e", "RADIANCE_HOME=/plugins:/opt/radiance/share/radiance"] if plugins else []),
       "-v", f"{y}:/etc/radiance/radiance.yaml:ro", image, "--config", "/etc/radiance/radiance.yaml")
    t0 = time.time(); ok = False
    while time.time() - t0 < 300:
        if up(PORT): ok = True; break
        if not sh("docker", "ps", "-q", "-f", f"name={NAME}").stdout.strip(): break
        time.sleep(1)
    log = lambda: (lambda r: r.stdout + r.stderr)(sh("docker", "logs", NAME))  # noqa: E731
    (out / f"{tag}.log").write_text(log())
    if not ok:
        print("   did not start:", *[l[:260] for l in log().splitlines() if l.startswith("E") or "radiance:" in l][-5:], sep="\n     ", flush=True)
    else:
        print(f"   up after {time.time() - t0:.0f} s; VRAM GiB {vram()}; RAM locked {mem_gib('Mlocked'):.1f} GiB, free {mem_gib('MemAvailable'):.1f}", flush=True)
        for l in log().splitlines():
            if re.search(r"leaves .* of its experts off the card|slab slots|holds? all|expert-balance", l): print("  ", l[:170], flush=True)
        reps = [int(x) for x in os.environ["REPS"].split(",")] if os.environ.get("REPS") else [(n - 1) % 3 + 1]
        for rep in [] if os.environ.get("NO_REPLAY") else reps:
            js = out / (f"{name}-{rep}.json" if rep > 1 else f"{name}.json")
            r = sh(sys.executable, str(HERE / "replay-bench.py"), "--host", f"http://127.0.0.1:{PORT}", "--json", str(js), "--rep", str(rep))
            print("  ", (r.stdout.strip() or r.stderr.strip()[-600:]), flush=True)
        for hook in filter(None, os.environ.get("HOOKS", "").split(":")):  # e.g. kld-hook.sh: NAME PORT OUTDIR
            r = sh(str(HERE / hook), tag, str(PORT), str(out)); print("  ", hook, (r.stdout + r.stderr[-300:]).strip().replace("\n", "\n   "), flush=True)
        (out / f"{tag}.log").write_text(log())
    sh("docker", "rm", "-f", NAME); time.sleep(3)


def main():
    out = Path(sys.argv[1]).resolve(); out.mkdir(parents=True, exist_ok=True)
    unknown = [a for a in sys.argv[2:] if a.split("@")[0] not in ARMS]
    if unknown or not sys.argv[2:]: sys.exit(f"unknown setups {unknown}; known: {' '.join(ARMS)}")
    if up(8090, "/health"): sys.exit("the router is running: stop it first")
    if any("radiance" in x for x in sh("docker", "ps", "--format", "{{.Image}}").stdout.split()): sys.exit("another Radiance container is running")
    stop = threading.Event(); threading.Thread(target=watchdog, args=(stop,), daemon=True).start()
    seen = {}
    try:
        for name in sys.argv[2:]:
            name, _, rep = name.partition("@"); seen[name] = int(rep) if rep else seen.get(name, 0) + 1
            run(name, out, seen[name])
    finally:
        sh("docker", "rm", "-f", NAME); stop.set(); print("== done", time.strftime("%H:%M"), flush=True)


if __name__ == "__main__":
    main()
