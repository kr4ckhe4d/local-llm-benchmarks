#!/usr/bin/env python3
"""Router child that serves a model with Radiance (Docker) instead of llama-server.

The llama.cpp router (fork, `router` branch) starts this for a preset that sets `router-exec` to this file. It gets
llama-server's arguments; it uses --model (a Radiance yaml, see qwen4-35B-A3B-iq6r.yaml), --port, --alias and
--sleep-idle-seconds and ignores the rest. It speaks the router's child protocol:
  stdout  cmd_child_to_router:state:{"state": "loading" | "ready"}
  stdin   cmd_router_to_child:exit, or EOF (the router went away)
The router proxies requests to 127.0.0.1:<port>, which is where Radiance listens (host network).

Image: RADIANCE_IMAGE or the release, unless the yaml has a top-level `router-image:` line (a fork build).

Cards: `tp: 1` runs on the R9700 (ROCm device 1), `tp: 2` on both cards (devices 0,1: the RX 9070 XT is rank 0);
RADIANCE_GPUS overrides.

Memory, both ways:
- Before starting, wait until every card it uses is free and enough RAM is available (the router only starts a
  child after the previous one exited, but the driver may still be releasing).
- On exit (router unload, idle timeout, error, SIGTERM), stop and remove the container and wait until the VRAM and
  pinned RAM are back before exiting, so the router's next model starts on a free card.
- A detached watchdog removes the container if this process dies without cleaning up (SIGKILL).
"""
import argparse, ctypes, json, os, re, select, signal, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path

import yaml

IMAGE = os.environ.get("RADIANCE_IMAGE", "stilldeadcode/radiance:latest")
GPUS_FOR_TP = {1: "1", 2: "0,1"}                  # ROCm device indices: 1 = R9700, 0 = RX 9070 XT
FREE_VRAM_MIB = {"0000:07:00.0": 1024,              # R9700: nothing else uses it
                 "0000:03:00.0": 2048}              # RX 9070 XT: drives the display, ~0.8 GiB at idle
# RAM to have available before starting: token embedding + vision encoder + staging ~2-3 GiB, Radiance's 4 GiB
# reserve, and the pinned host pool and prefix tier (host-pool-mib + prefix-cache-mib, added in main); the n-gram
# table is read from disk
NEED_RAM_GIB = 8
LOAD_TIMEOUT = 900


def log(msg):
    print(f"radiance-child: {msg}", file=sys.stderr, flush=True)


def state(s):
    print("cmd_child_to_router:state:" + json.dumps({"state": s, "payload": {}}), flush=True)


def vram_used_mib():
    """{PCI address: VRAM used in MiB} for the two serving cards."""
    out = {}
    for d in Path("/sys/class/drm").glob("card*/device"):
        pci = d.resolve().name
        if pci not in FREE_VRAM_MIB:
            continue
        try:
            out[pci] = int((d / "mem_info_vram_used").read_text()) // 2**20
        except (OSError, ValueError):
            pass
    return out


CARDS = list(FREE_VRAM_MIB)   # narrowed in main to the cards this config uses


def cards_free():
    v = vram_used_mib()
    return all(v.get(c, 0) < FREE_VRAM_MIB[c] for c in CARDS), v


def vram_text(v=None):
    v = v if v is not None else vram_used_mib()
    return ", ".join(f"{c[5:7]}:00 {v.get(c, '?')} MiB" for c in CARDS)


def mem_available_gib():
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 2**20
    return 0.0


def wait_free(what, timeout, need_ram=0.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        (free, v), r = cards_free(), mem_available_gib()
        if free and r >= need_ram:
            log(f"{what}: VRAM used {vram_text(v)}, RAM available {r:.1f} GiB ({time.time() - t0:.1f} s)")
            return True
        time.sleep(0.25)
    log(f"{what}: still VRAM used {vram_text()}, RAM available {mem_available_gib():.1f} GiB after {timeout} s")
    return False


def http_ok(url):
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def metrics(port):
    """(requests in flight, requests finished): idle when the first is 0 and the second stops moving."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics", timeout=2) as r:
            text = r.read().decode(errors="replace")
    except Exception:
        return None
    busy = done = 0.0
    for line in text.splitlines():
        if line.startswith(("vllm:num_requests_running", "vllm:num_requests_waiting")):
            busy += float(line.rsplit(" ", 1)[1])
        elif line.startswith("vllm:request_success_total"):
            done += float(line.rsplit(" ", 1)[1])
    return busy, done


def main():
    if os.environ.get("LLAMA_SERVER_CHILD_ROLE", "instance") not in ("", "instance"):
        log(f"role {os.environ['LLAMA_SERVER_CHILD_ROLE']} is not supported (only serving)")
        return 1
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("-m", "--model", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("-a", "--alias", default="radiance")
    ap.add_argument("--sleep-idle-seconds", type=int, default=-1)
    a, rest = ap.parse_known_args()
    log(f"args: model {a.model} port {a.port} alias {a.alias} sleep-idle {a.sleep_idle_seconds}; ignored {rest}")

    # read the paths with a parser, but edit the text: a YAML round trip turns Radiance's `on` into `true`
    text = Path(a.model).read_text()
    cfg = yaml.safe_load(text)
    (mid, mcfg), = cfg["models"].items()
    global CARDS
    tp = int(mcfg.get("tp", 1))
    gpus = os.environ.get("RADIANCE_GPUS", GPUS_FOR_TP.get(tp, ""))
    if len(gpus.split(",")) != tp:
        log(f"tp {tp} needs {tp} cards; set RADIANCE_GPUS (have '{gpus}')")
        return 1
    CARDS = ["0000:07:00.0"] if gpus == "1" else list(FREE_VRAM_MIB)
    need_ram = NEED_RAM_GIB + (float(mcfg.get("host-pool-mib", 0)) + float(mcfg.get("prefix-cache-mib", 0))) / 1024
    text, n_server = re.subn(r"(?m)^server:.*$", f"server: {{host: 127.0.0.1, port: {a.port}}}", text)
    if not n_server:
        text = f"server: {{host: 127.0.0.1, port: {a.port}}}\n" + text
    # the router forwards the request's "model" as given, the preset name, and Radiance only answers to its own id
    text, n_model = re.subn(rf"(?m)^(\s+){re.escape(mid)}:\s*$", rf"\g<1>{a.alias}:", text)
    if n_model != 1:
        log(f"could not find the model key '{mid}' in {a.model}")
        return 1
    # router-env: {NAME: value, ...} on one top-level line: environment for the container (Radiance's opt-in switches,
    # docs/GUIDE.md), not a Radiance key, so the line is taken out of the config the container reads
    env = {str(k): str(v) for k, v in (cfg.get("router-env") or {}).items()}
    text = re.sub(r"(?m)^router-env:.*\n?", "", text)
    if env:
        log("container env: " + " ".join(f"{k}={v}" for k, v in env.items()))
    # router-image: one top-level line naming the Docker image for this preset (a fork build for a model the release
    # cannot serve), instead of RADIANCE_IMAGE / the release; taken out like router-env
    image = str(cfg.get("router-image") or IMAGE)
    text = re.sub(r"(?m)^router-image:.*\n?", "", text)
    if image != IMAGE:
        log(f"image {image} (this preset's router-image)")
    mounts = {str(Path(mcfg["model"]).parent): "ro"}
    # ngram-placement disk=DIR / ram=DIR: the table's own file lives in DIR (filled on the first start)
    ng = str(mcfg.get("ngram-placement", ""))
    if ng.startswith(("disk=", "ram=")):
        d = ng.split("=", 1)[1]
        Path(d).mkdir(parents=True, exist_ok=True)
        mounts[d] = "rw"
    if mcfg.get("checkpoint-dir"):
        Path(mcfg["checkpoint-dir"]).mkdir(parents=True, exist_ok=True)
        mounts[mcfg["checkpoint-dir"]] = "rw"
    if mcfg.get("override-chat-template"):  # a .jinja on the host, mounted at the same path
        mounts.setdefault(str(Path(mcfg["override-chat-template"]).parent), "ro")
    cfg_file = Path(tempfile.gettempdir()) / f"radiance-child-{os.getpid()}.yaml"
    cfg_file.write_text(text)
    name = f"radiance-router-{os.getpid()}"

    state("loading")
    # leftovers from a crashed run hold VRAM and pinned RAM
    old = subprocess.run(["docker", "ps", "-aq", "-f", "label=radiance-router"], capture_output=True, text=True).stdout.split()
    if old:
        log(f"removing {len(old)} leftover container(s)")
        subprocess.run(["docker", "rm", "-f", *old], capture_output=True)
    wait_free("before", 60, need_ram)

    cmd = ["docker", "run", "-d", "--name", name, "--label", "radiance-router", "--network", "host", "--init",
           "--ulimit", "memlock=-1", "--device", "/dev/kfd", "--device", "/dev/dri", "--security-opt", "seccomp=unconfined",
           "-e", f"ROCR_VISIBLE_DEVICES={gpus}", "-v", f"{cfg_file}:/etc/radiance/radiance.yaml:ro"]
    for g in ("render", "video"):
        try:
            import grp
            cmd += ["--group-add", str(grp.getgrnam(g).gr_gid)]
        except KeyError:
            pass
    for host, mode in mounts.items():
        cmd += ["-v", f"{host}:{host}:{mode}"]
    for k, v in env.items():
        cmd += ["-e", f"{k}={v}"]
    cmd += [image, "--config", "/etc/radiance/radiance.yaml"]
    # watchdog, started before the container: it waits for EOF on a pipe only this process holds, which comes when this
    # process ends in any way (a SIGKILL included; `kill -0` would not do, a dead child the router has not reaped yet
    # still answers it), then removes the container so it cannot keep the card and the RAM
    rfd, wfd = os.pipe()   # not inherited by the other children
    subprocess.Popen(["sh", "-c", f"cat >/dev/null; docker rm -f {name} >/dev/null 2>&1; rm -f {cfg_file}"],
                     stdin=rfd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    os.close(rfd)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        log("docker run failed: " + r.stderr.strip())
        return 1
    # the log follower dies with this process: left running, it would hold the router's stderr pipe open, and the
    # router waits for that pipe to close before it reaps the child and marks the model unloaded
    logs = subprocess.Popen(["docker", "logs", "-f", name], stdout=sys.stderr, stderr=sys.stderr,
                            preexec_fn=lambda: ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGKILL))  # PR_SET_PDEATHSIG

    stopping = threading.Event()

    def cleanup(reason):
        if stopping.is_set():
            return
        stopping.set()
        log(f"stopping ({reason}): VRAM used {vram_text()}, RAM available {mem_available_gib():.1f} GiB")
        # one card exits in ~1 s; with tp 2 Radiance 2.8 prints both ranks' final stats and then hangs until killed,
        # so a short grace. A kill loses nothing: the driver frees VRAM and pinned RAM when the process dies.
        subprocess.run(["docker", "stop", "-t", "5", name], capture_output=True)
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)
        logs.terminate()
        wait_free("after", 60)
        cfg_file.unlink(missing_ok=True)

    def on_signal(sig, _):
        cleanup(signal.Signals(sig).name)
        sys.exit(0)
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    def alive():
        out = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", name], capture_output=True, text=True).stdout
        return out.strip() == "true"

    t0 = time.time()
    while not http_ok(f"http://127.0.0.1:{a.port}/v1/models"):
        if not alive() or time.time() - t0 > LOAD_TIMEOUT:
            log("Radiance did not come up")
            cleanup("load failed")
            return 1
        time.sleep(0.5)
    log(f"ready after {time.time() - t0:.1f} s")
    state("ready")

    last_change, last = time.time(), None
    buf = b""
    while True:
        rl, _, _ = select.select([sys.stdin.buffer], [], [], 2.0)
        if rl:
            chunk = os.read(sys.stdin.fileno(), 4096)
            if not chunk:
                cleanup("router closed stdin")
                return 0
            buf += chunk
            if b"cmd_router_to_child:exit" in buf:
                cleanup("router asked to unload")
                return 0
            buf = buf[-64:]
        if not alive():
            log("container exited")
            cleanup("container exited")
            return 1
        if a.sleep_idle_seconds > 0:
            m = metrics(a.port)
            if m is not None and (m[0] > 0 or m != last):
                last, last_change = m, time.time()
            elif time.time() - last_change > a.sleep_idle_seconds:
                # llama-server sleeps by freeing its memory; here that means exiting. The router marks the model
                # unloaded and loads it again on the next request.
                cleanup(f"idle {a.sleep_idle_seconds} s")
                return 0


if __name__ == "__main__":
    sys.exit(main())
