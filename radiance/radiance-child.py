#!/usr/bin/env python3
"""Router child that serves a model with Radiance (Docker) instead of llama-server.

The llama.cpp router (fork, `router` branch) starts this for a preset that sets `router-exec` to this file. It gets
llama-server's arguments; it uses --model (a Radiance yaml, see qwen4-35B-A3B-iq6r.yaml), --port, --alias and
--sleep-idle-seconds and ignores the rest. It speaks the router's child protocol:
  stdout  cmd_child_to_router:state:{"state": "loading" | "ready"}
  stdin   cmd_router_to_child:exit, or EOF (the router went away)
The router proxies requests to 127.0.0.1:<port>, which is where Radiance listens (host network).

Memory, both ways:
- Before starting, wait until the R9700's VRAM is free and enough RAM is available (the router only starts a child
  after the previous one exited, but the driver may still be releasing).
- On exit (router unload, idle timeout, error, SIGTERM), stop and remove the container and wait until the VRAM and
  pinned RAM are back before exiting, so the router's next model starts on a free card.
- A detached watchdog removes the container if this process dies without cleaning up (SIGKILL).
"""
import argparse, ctypes, json, os, re, select, signal, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path

import yaml

IMAGE = os.environ.get("RADIANCE_IMAGE", "stilldeadcode/radiance:latest")
GPU = os.environ.get("RADIANCE_GPU", "1")          # ROCm device index of the R9700
FREE_VRAM_MIB = 1024                                # the card counts as free below this
NEED_RAM_GIB = 8                                    # locked: token embedding + vision encoder + pools ~2-3 GiB, plus Radiance's 4 GiB reserve (the n-gram table is read from disk)
LOAD_TIMEOUT = 900


def log(msg):
    print(f"radiance-child: {msg}", file=sys.stderr, flush=True)


def state(s):
    print("cmd_child_to_router:state:" + json.dumps({"state": s, "payload": {}}), flush=True)


def r9700_vram_used_mib():
    best = None
    for d in Path("/sys/class/drm").glob("card*/device"):
        try:
            total = int((d / "mem_info_vram_total").read_text())
            used = int((d / "mem_info_vram_used").read_text())
        except (OSError, ValueError):
            continue
        if best is None or total > best[0]:
            best = (total, used)
    return best[1] // 2**20 if best else 0


def mem_available_gib():
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 2**20
    return 0.0


def wait_free(what, timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        v, r = r9700_vram_used_mib(), mem_available_gib()
        if v < FREE_VRAM_MIB and (what == "after" or r >= NEED_RAM_GIB):
            log(f"{what}: R9700 VRAM used {v} MiB, RAM available {r:.1f} GiB ({time.time() - t0:.1f} s)")
            return True
        time.sleep(0.25)
    log(f"{what}: still R9700 VRAM used {r9700_vram_used_mib()} MiB, RAM available {mem_available_gib():.1f} GiB "
        f"after {timeout} s")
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
    text, n_server = re.subn(r"(?m)^server:.*$", f"server: {{host: 127.0.0.1, port: {a.port}}}", text)
    if not n_server:
        text = f"server: {{host: 127.0.0.1, port: {a.port}}}\n" + text
    # the router forwards the request's "model" as given, the preset name, and Radiance only answers to its own id
    text, n_model = re.subn(rf"(?m)^(\s+){re.escape(mid)}:\s*$", rf"\g<1>{a.alias}:", text)
    if n_model != 1:
        log(f"could not find the model key '{mid}' in {a.model}")
        return 1
    mounts = {str(Path(mcfg["model"]).parent): "ro"}
    if mcfg.get("checkpoint-dir"):
        Path(mcfg["checkpoint-dir"]).mkdir(parents=True, exist_ok=True)
        mounts[mcfg["checkpoint-dir"]] = "rw"
    cfg_file = Path(tempfile.gettempdir()) / f"radiance-child-{os.getpid()}.yaml"
    cfg_file.write_text(text)
    name = f"radiance-router-{os.getpid()}"

    state("loading")
    # leftovers from a crashed run hold VRAM and pinned RAM
    old = subprocess.run(["docker", "ps", "-aq", "-f", "label=radiance-router"], capture_output=True, text=True).stdout.split()
    if old:
        log(f"removing {len(old)} leftover container(s)")
        subprocess.run(["docker", "rm", "-f", *old], capture_output=True)
    wait_free("before", 60)

    cmd = ["docker", "run", "-d", "--name", name, "--label", "radiance-router", "--network", "host", "--init",
           "--ulimit", "memlock=-1", "--device", "/dev/kfd", "--device", "/dev/dri", "--security-opt", "seccomp=unconfined",
           "-e", f"ROCR_VISIBLE_DEVICES={GPU}", "-v", f"{cfg_file}:/etc/radiance/radiance.yaml:ro"]
    for g in ("render", "video"):
        try:
            import grp
            cmd += ["--group-add", str(grp.getgrnam(g).gr_gid)]
        except KeyError:
            pass
    for host, mode in mounts.items():
        cmd += ["-v", f"{host}:{host}:{mode}"]
    cmd += [IMAGE, "--config", "/etc/radiance/radiance.yaml"]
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
        log(f"stopping ({reason}): R9700 VRAM used {r9700_vram_used_mib()} MiB, RAM available {mem_available_gib():.1f} GiB")
        subprocess.run(["docker", "stop", "-t", "20", name], capture_output=True)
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
