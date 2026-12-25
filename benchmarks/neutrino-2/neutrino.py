#!/usr/bin/env python3
"""Neutrino-2 on a small computer, with or without a graphics card, in two commands:

  python3 neutrino.py setup     builds the program, downloads the model and finds the quickest settings for this computer
  python3 neutrino.py start     starts it: a chat page on http://127.0.0.1:8080, with an OpenAI-compatible API under /v1

Needs Linux, a processor with AVX2 (nearly all since 2015) and 8 GB of free memory; a graphics card helps from 3 GB of its own memory on. The setup takes 17 GB of disk space, 6 GB of
which stay in use, and these programs: git, cmake, a C++ compiler, curl and uv. A graphics card also needs the Vulkan driver, the Vulkan and SPIR-V headers and glslc:

  Arch     sudo pacman -S --needed git cmake gcc curl uv vulkan-icd-loader vulkan-headers spirv-headers shaderc
  Ubuntu   sudo apt install git cmake g++ curl libvulkan-dev spirv-headers glslc        (uv: https://docs.astral.sh/uv)
  Fedora   sudo dnf install git cmake gcc-c++ curl uv vulkan-loader-devel vulkan-headers spirv-headers-devel glslc

Everything goes into one folder (--folder, ~/neutrino-2 unless given). Deleting that folder removes it all. More: neutrino-2.md in this repository.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = {  # file: repository on Hugging Face, checksum, GB
    "neutrino-2-server.weights":       ("Neutrino-2",       "6829da9862772172c0b299a882e1529d4fbdf615f32700a428912c63bdeac7be", 4.8),
    "neutrino-2-draft-server.weights": ("Neutrino-2-Draft", "944a3108b1f71405c511f8b38433926332d243b5d76780ad9b2b55e0db810718", 0.1),
}
WHEEL = "fermion-research==0.3.26"  # the makers' package: the converter takes the tokenizer and the tables of the format from it

# MiB of memory. The experts of each layer are nearly all of the model, and a token needs only 8 of a layer's 128. So they can stay in the computer's own memory, where the card reads what
# it needs. The layers outside the loop come first: they run once for a token, those in it (6 to 17) three times
EXPERTS = [139, 153, 128, 147, 156, 166, 163, 164, 173, 168, 178, 185, 175, 180, 176, 180, 185, 190, 143, 142, 146, 155, 164, 166]
FIRST = [0, 1, 2, 3, 4, 5, 18, 19, 20, 21, 22, 23, 17, 16, 15, 14, 13, 12, 11, 10, 9, 8, 7, 6]
OTHER = 1730                        # what else has to be on the card
SPARE = 300                         # left alone for the desktop and the driver
WORDS = 467                         # the table of the words, on the card only if there is room to spare

THINKING = {"off": 0, "low": 2048, "medium": 4096, "high": 12288}  # the makers' limits, in tokens


def window_size(tokens):
    return tokens // 32


def say(text):
    print(f"\n== {text}", flush=True)


def run(*command, **options):
    subprocess.run([str(c) for c in command], check=True, **options)


# ---------------------------------------------------------------- setup


def check_programs():
    missing = [p for p in ("git", "cmake", "c++", "curl", "uv") if not shutil.which(p)]
    if missing:
        raise SystemExit(f"Please install {', '.join(missing)} first. The commands are at the top of this file, or: python3 neutrino.py --help")
    if sys.platform != "linux":
        raise SystemExit("This works on Linux only. The makers have a program for Macs, and for Windows with an NVIDIA card of 8 GB or more: pip install fermion-research, then: fermion chat neutrino-2")
    if "avx2" not in Path("/proc/cpuinfo").read_text():
        print("Note: this processor has no AVX2, so without a graphics card this will be far too slow to use.")


def download(folder):
    weights = folder / "weights"
    weights.mkdir(parents=True, exist_ok=True)
    for name, (repo, checksum, size) in FILES.items():
        file, part = weights / name, weights / (name + ".part")
        if file.exists():
            continue
        say(f"Downloading {name} ({size} GB)")
        run("curl", "-L", "--fail", "--retry", "5", "-C", "-", "-o", part, f"https://huggingface.co/FermionResearch/{repo}/resolve/main/{name}")
        seen = hashlib.sha256()
        with open(part, "rb") as f:
            while block := f.read(1 << 24):
                seen.update(block)
        if seen.hexdigest() != checksum:
            part.unlink()
            raise SystemExit(f"{name} arrived damaged, or the makers replaced it since 2026-12-24. Run the setup again; if it happens twice, this script is out of date.")
        part.rename(file)


def convert(folder):
    model, draft = folder / "gguf/neutrino-2-packed.gguf", folder / "gguf/neutrino-2-draft.gguf"
    if model.exists() and draft.exists():
        return
    say("Converting the model (a few minutes)")
    tools = folder / "converter"
    python = tools / "venv/bin/python"
    if not python.exists():
        run("uv", "venv", "-q", "--python", "3.13", tools / "venv")
    run("uv", "pip", "install", "-q", "--python", python, "--index-url", "https://download.pytorch.org/whl/cpu", "torch")
    run("uv", "pip", "install", "-q", "--python", python, "numpy", "pyyaml", "tqdm", "tokenizers", "jinja2", "requests")
    run("uv", "pip", "install", "-q", "--python", python, "--no-deps", "--target", tools / "makers", WHEEL)
    script, weights = folder / "port/neutrino2-vulkan/convert_neutrino2_to_gguf.py", folder / "weights"
    env = dict(os.environ, PYTHONPATH=f"{tools / 'makers'}:{folder / 'port/llama.cpp/gguf-py'}")
    # the makers' package is closed code. It needs no network, so it gets none where that can be arranged
    alone = ["bwrap", "--dev-bind", "/", "/", "--unshare-net"]
    if not shutil.which("bwrap") or subprocess.run([*alone, "true"], capture_output=True).returncode:
        alone = []
    for out, extra in ((model, ["--mode", "packed"]), (draft, ["--draft", weights / "neutrino-2-draft-server.weights"])):
        if not out.exists():
            part = out.with_suffix(".part")
            run(*alone, python, script, weights / "neutrino-2-server.weights", *extra, "--out", part, "--force", env=env)
            part.rename(out)
    shutil.rmtree(tools)  # 1 GB, only for this step


# ---------------------------------------------------------------- the settings


def program(folder):
    return folder / "port/llama.cpp/build/bin/llama-server"


def find_cards(folder):
    text = subprocess.run([program(folder), "-lv", "5", "--list-devices"], capture_output=True, text=True)
    text = text.stdout + text.stderr
    cards = []
    for index, name, shared, dot in re.findall(r"ggml_vulkan: (\d+) = (.+?) \([^()]*\) \| uma: (\d) .*?int dot: (\d)", text):
        memory = re.search(rf"Vulkan{index}: .*\((\d+) MiB, (\d+) MiB free\)", text)
        if memory and dot == "1" and "llvmpipe" not in name:
            cards.append({"index": index, "name": name, "shared": shared == "1", "free": int(memory[2])})
    return cards


def plan_card(card, window=None):
    """How to use a card with this much free memory: the largest window with the whole model on the card, or else a small one and as few experts as possible outside of it"""
    room = card["free"] - SPARE - OTHER
    for tokens in [window] if window else (131072, 98304, 65536, 49152, 32768):
        if room >= window_size(tokens) + sum(EXPERTS):
            return {"window": tokens, "outside": 0, "words": room >= window_size(tokens) + sum(EXPERTS) + WORDS}
    best = None
    for tokens in [window] if window else (16384, 8192):
        for n in range(len(FIRST) + 1):
            if room >= window_size(tokens) + sum(EXPERTS) - sum(EXPERTS[i] for i in FIRST[:n]):
                # the smaller window if that keeps the layers of the loop on the card
                if best is None or (best["outside"] > 12 and n < best["outside"]):
                    best = {"window": tokens, "outside": n, "words": False}
                break
    return best


def server_command(folder, s, port, thinking="medium", page=True, host="127.0.0.1"):
    command = [str(program(folder)), "-m", str(folder / "gguf/neutrino-2-packed.gguf"), "-c", str(s["window"]), "-np", "1", "--temp", "0.6", "--top-p", "0.95",
               "-md", str(folder / "gguf/neutrino-2-draft.gguf"), "--spec-type", "draft-dspark", "--spec-draft-sampling", "probabilistic", "--spec-draft-n-max", "2",
               "--spec-draft-n-ubatch", str(min(128, s["batch"])), "-ub", str(s["batch"]), "--host", host, "--port", str(port)]
    if thinking == "off":
        command += ["--reasoning", "off"]
    else:
        command += ["--reasoning-effort", thinking, "--reasoning-budget", str(THINKING[thinking]), "--reasoning-budget-message", "\n\nTime to summarize and give the final answer."]
    env = dict(os.environ)
    if s["card"] is None:
        command += ["-ngl", "0", "-ngld", "0", "-dev", "none", "-devd", "none"]
        env["GGML_VK_VISIBLE_DEVICES"] = ""
    else:
        place = ["token_embd.weight=" + ("Vulkan0" if s["words"] else "Vulkan0_RAM")]
        if s["outside"]:
            place.append(rf"blk\.({'|'.join(str(i) for i in FIRST[:s['outside']])})\.ffn_(gate_up|down)_exps\.tb_data=Vulkan0_RAM")
        command += ["-ngl", "99", "-ngld", "99", "-ot", ",".join(place)]
        env["GGML_VK_VISIBLE_DEVICES"] = s["card"]
    if not page:
        command += ["--no-webui"]
    return command, env


def ask(port, question, tokens):
    body = {"messages": [{"role": "user", "content": question}], "max_tokens": tokens, "seed": 1, "reasoning_effort": "none"}
    request = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as answer:
        r = json.load(answer)
    return r["choices"][0]["message"]["content"], r["timings"]


def measure(folder, s):
    """Starts the server with these settings, checks one answer and returns tokens a second for writing and reading, or None if it doesn't work"""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    command, env = server_command(folder, s, port, page=False)
    log = folder / "try.log"
    with open(log, "w") as out:
        server = subprocess.Popen(command, env=env, stdout=out, stderr=subprocess.STDOUT)
    try:
        for _ in range(600):
            if server.poll() is not None:
                return None
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        if "Paris" not in ask(port, "What is the capital of France?", 40)[0]:
            return None
        text = "The ferry leaves the harbour at nine and the harbour master writes the time in a green book. " * 12
        a = ask(port, text + "\n\nWrite a Python function that takes such a line and returns the hour as a number.", 80)[1]
        b = ask(port, "My bread is dense every time. What should I check first?", 80)[1]
        return round(1000 * (a["predicted_n"] + b["predicted_n"]) / (a["predicted_ms"] + b["predicted_ms"]), 1), round(a["prompt_per_second"])
    except (OSError, KeyError, ValueError):
        return None
    finally:
        server.terminate()
        try:
            server.wait(20)
        except subprocess.TimeoutExpired:
            server.kill()


def describe(s):
    if s["card"] is None:
        return f"processor only, {s['window']:,} tokens of memory for the conversation"
    where = "the whole model on it" if not s["outside"] else f"{s['outside']} of 24 layers' experts in the computer's memory"
    return f"{s['name']}, {where}, {s['window']:,} tokens for the conversation"


def tune(folder, window=None, limit=None, use_card=True):
    say("Looking for the quickest settings")
    tries = []
    for card in find_cards(folder) if use_card else []:
        if limit and not card["shared"]:
            card["free"] = min(card["free"], int(limit * 1024))
        if card["shared"]:  # graphics inside the processor. Small steps, as a long one can make the screen freeze
            tries.append({"card": card["index"], "name": card["name"], "window": window or 16384, "outside": 0, "words": True, "batch": 32})
        elif p := plan_card(card, window):
            tries.append({"card": card["index"], "name": card["name"], "batch": 512, **p})
        else:
            print(f"   {card['name']}: only {card['free']} MiB free, too little")
    tries.sort(key=lambda s: (s["outside"], -s["window"], s["batch"] < 512))
    if not tries or tries[0]["outside"] or tries[0]["batch"] < 512:
        tries.append({"card": None, "name": "processor", "window": window or 16384, "outside": 0, "words": False, "batch": 512})
    else:
        tries = [s for s in tries if not s["outside"] and s["batch"] == 512]  # a card that holds it all is quicker than anything else here
    best = None
    for s in tries:
        speed = measure(folder, s)
        if speed and s["batch"] < 512:  # as much at a time as such a chip reads in half a second
            while s["batch"] < 512 and s["batch"] * 4 <= speed[1]:
                s["batch"] *= 2
        s["writes"], s["reads"] = speed or (0, 0)
        print(f"   {describe(s)}: " + (f"writes {speed[0]} tokens a second, reads {speed[1]}" if speed else "does not work here"), flush=True)
        if speed and (best is None or s["writes"] > best["writes"]):
            best = s
    if best is None:
        raise SystemExit(f"Nothing worked. The last attempt's messages are in {folder / 'try.log'}")
    (folder / "settings.json").write_text(json.dumps(best, indent=1))
    print(f"Chosen: {describe(best)}")


# ---------------------------------------------------------------- commands


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("setup", "tune", "start"), help="tune: look for the quickest settings again, for example after a change of hardware")
    p.add_argument("--folder", type=Path, default=Path.home() / "neutrino-2")
    p.add_argument("--window", type=int, help="setup, tune: how many tokens a conversation can have, up to 131072. Without it, as many as fit well")
    p.add_argument("--card-memory", type=float, metavar="GB", help="setup, tune: take no more than this from a graphics card, for example to leave room for other programs")
    p.add_argument("--no-card", action="store_true", help="setup, tune: leave graphics cards alone")
    p.add_argument("--yes", action="store_true", help="setup: I have read the makers' licence and accept it")
    p.add_argument("--thinking", choices=THINKING, help="start: how long it may think before it answers. Without it: medium, or off below 30 tokens a second")
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--host", default="127.0.0.1", help="start: 0.0.0.0 lets other computers in your network use it")
    a, more = p.parse_known_args()
    folder = a.folder.expanduser().resolve()
    settings = folder / "settings.json"

    if a.command == "setup":
        check_programs()
        if not a.yes:
            print("Neutrino-2 belongs to Fermion Research and comes under their Community License 1.1: free for personal use, study and research, and for organisations with less than\n"
                  "US$1 million in revenue and funding (commercial use needs a free registration). Its text: https://huggingface.co/FermionResearch/Neutrino-2/blob/main/LICENSE.md")
            if input("Do you accept it? [y/N] ").strip().lower() not in ("y", "yes"):
                raise SystemExit("Nothing was downloaded.")
        folder.mkdir(parents=True, exist_ok=True)
        if not program(folder).exists():
            say("Building the program (5 to 30 minutes)")
            run("bash", HERE / "build.sh", folder, env=dict(os.environ, UI="ON", TESTS="OFF"))
        download(folder)
        convert(folder)
        tune(folder, a.window, a.card_memory, not a.no_card)
        used = sum(f.stat().st_size for f in (folder / "weights").iterdir()) / 1e9
        print(f"\nReady. Start it with: python3 {Path(__file__).name} start" + (f" --folder {folder}" if folder != Path.home() / "neutrino-2" else ""))
        print(f"The downloaded files in {folder / 'weights'} ({used:.1f} GB) are no longer needed.")
    elif a.command == "tune":
        tune(folder, a.window, a.card_memory, not a.no_card)
    else:
        if not settings.exists():
            raise SystemExit("Run the setup first: python3 neutrino.py setup")
        s = json.loads(settings.read_text())
        thinking = a.thinking or ("medium" if s["writes"] >= 30 else "off")
        command, env = server_command(folder, s, a.port, thinking, host=a.host)
        print(f"{describe(s)}. About {s['writes']:.0f} tokens a second, thinking {thinking}.\nChat page: http://127.0.0.1:{a.port}   Stop it with Ctrl+C.   (Powered by Neutrino, Fermion Research)", flush=True)
        os.execve(command[0], command + more, env)


if __name__ == "__main__":
    main()
