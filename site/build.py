#!/usr/bin/env python3
"""Build the research site into site/dist/.

Only files git would publish are used (tracked + untracked-but-not-ignored), so
anything .gitignore keeps out of the record (handover.md, session logs) stays out
of the site too.

    python3 site/build.py            # -> site/dist/
"""
import posixpath
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from statistics import median
from pathlib import Path
from urllib.parse import unquote

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
DIST = SITE / "dist"
ASSETS = SITE / "assets"

TEXT_EXT = {".txt", ".log", ".py", ".sh", ".json", ".jsonl", ".md", ".ini", ".c", ".template",
            ".jinja", ".csv", ".tsv", ".diff", ".patch", ".yaml", ".yml", ".toml", ".lock", "",
            ".cpp", ".hpp", ".h", ".hip", ".cu", ".cmake", ".bat", ".html", ".js", ".css", ".ts", ".mjs"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"}
TOP_LEVEL_EXT = {".sh", ".py", ".ini", ".template", ".jinja"}
MAX_TEXT = 4_000_000


# ---------------------------------------------------------------- projects
HOME = Path.home()


def _order(first):
    return lambda p: (first.index(p) if p in first else len(first), p.lower())


PROJECTS = [
    {   # this repo: tracked + untracked-not-ignored (new benchmark folders count as published)
        "id": "bench", "name": "local-llm-benchmarks", "root": ROOT, "prefix": "",
        "repo": "kr4ckhe4d/local-llm-benchmarks", "branch": "main", "untracked": True,
        "title": "RDNA4 llama.cpp benchmarks",
        "blurb": "Measured local LLMs on RX 9070 XT + Radeon AI PRO R9700 with llama.cpp and ROCm: "
                 "throughput, VRAM fit, KLD vs BF16, MTP, long context, code quality, coding agents.",
        "doc": lambda f: f.endswith(".md") and ("/" not in f or f == "benchmarks/README.md" or re.match(r"loop templates/[^/]+/README\.md$", f)),
        "raw": lambda f: (f.startswith(("benchmarks/", "character-maker/", "aider-driver/", "templates/", "loop templates/"))
                          or ("/" not in f and Path(f).suffix in TOP_LEVEL_EXT) or f.endswith(".md")),
        "order": _order(["README.md", "r9700+rx9070.md"]),
    },
    {
        "id": "densemoe", "name": "dense-moe-research", "root": HOME / "code/dense-moe", "prefix": "dense-moe/",
        "repo": "kr4ckhe4d/dense-moe-research", "branch": "master", "untracked": False,
        "title": "Dense to MoE",
        "blurb": "Can a dense LLM be made sparse for faster local inference? Qwen3.5-9B FFNs converted to "
                 "Mixture-of-Experts with Triton kernels on RDNA4, against GGUF quants, MTP and DFlash.",
        "doc": lambda f: f.endswith(".md") and ("/" not in f or re.match(r"docs/[^/]+\.md$", f)),
        "raw": lambda f: not f.startswith(".ai/"),
        "order": _order(["README.md", "docs/conclusions.md", "docs/writeup.md", "docs/findings.md",
                         "docs/research.md", "docs/request_subsets.md", "docs/mtp_chaintune.md", "docs/mtp_tree.md", "docs/sparse_attention.md", "docs/tensor_split.md", "docs/prior_work.md", "docs/fork_grid.md", "docs/depth.md", "docs/shortlist.md", "docs/lenient.md", "docs/fast27b.md", "docs/dflash.md", "docs/mtp_tuning.md",
                         "docs/offload.md", "docs/upstream_mmvq.md", "docs/phase3_research.md",
                         "docs/phase3_findings.md", "docs/architecture.md", "docs/environment.md",
                         "docs/roadmap.md", "requirements.md", "gpt-review.md"]),
    },
    {   # a fork of Strata; only oss/ (the gpt-oss engine) is this research, the rest is upstream.
        # A finished experiment: cloned for the site only, outside ~/code so it is not mistaken for ~/code/Strata.
        "id": "strataoss", "name": "Strata-oss", "root": HOME / ".local/share/research-site/Strata-oss", "prefix": "strata-oss/",
        "repo": "kr4ckhe4d/Strata-oss", "branch": "main", "untracked": False, "subdir": "oss",
        "title": "strata-oss: gpt-oss-120b on a normal PC",
        "blurb": "A gpt-oss (120b/20b) engine on Strata's mechanism: hot experts in VRAM across two cards, "
                 "the rest computed on the CPU from pinned RAM. 91-101 tok/s against llama.cpp's 50.5.",
        "doc": lambda f: f in ("oss/README.md", "oss/FINDINGS.md", "oss/NEXT.md", "oss/PORTING.md",
                               "oss/paper/strata-oss.md"),
        "raw": lambda f: f.startswith("oss/"),
        "order": _order(["oss/README.md", "oss/FINDINGS.md", "oss/paper/strata-oss.md",
                         "oss/PORTING.md", "oss/NEXT.md"]),
    },
    {   # CLAUDE.md is session instructions and notes/photon-paper.* is the third-party paper: both stay off the site.
        # The agent replay set (results/**/replay.jsonl, pi session content) is git-ignored there, so never published.
        "id": "photon", "name": "photon-scout", "root": HOME / "code/photon-scout", "prefix": "photon-scout/",
        "repo": "kr4ckhe4d/photon-scout", "branch": "main", "untracked": False,
        "title": "PHOTON scout",
        "blurb": "Is Fujitsu's PHOTON hierarchical generation, via the community rebuild, worth anything on one R9700? "
                 "Plus n-gram drafting on top of MTP and multi-stream decode scaling for Qwen4-35B-A3B in llama.cpp.",
        "doc": lambda f: f in ("README.md", "FINDINGS.md", "REQUIREMENTS.md", "PLAN.md", "notes/rebuild-design.md",
                               "notes/background.md"),
        "raw": lambda f: f.startswith(("scripts/", "results/", "media/")) or f in (
            "README.md", "FINDINGS.md", "REQUIREMENTS.md", "PLAN.md", "notes/rebuild-design.md", "notes/background.md"),
        "order": _order(["README.md", "FINDINGS.md", "notes/rebuild-design.md", "REQUIREMENTS.md", "PLAN.md",
                         "notes/background.md"]),
    },
    {   # HANDOVER.md is session notes, kept off the site like this repo's handover.md
        "id": "moeinspector", "name": "moe-inspector", "root": HOME / "code/moe-inspector",
        "prefix": "moe-inspector/", "repo": "kr4ckhe4d/moe-inspector", "branch": "main", "untracked": False,
        "title": "MoE Inspector",
        "blurb": "A GUI for looking inside a Mixture-of-Experts model while it generates: per-token expert "
                 "routing heatmaps, expert and layer ablation sweeps, prompt contrast, a Strata view of what the "
                 "VRAM cache keeps, and a live view to watch, load, unload and chat with any model running on the box.",
        "doc": lambda f: f == "README.md",
        "raw": lambda f: f != "HANDOVER.md",
        "order": _order(["README.md"]),
    },
]


def git(proj, *args):
    return subprocess.run(["git", *args], cwd=proj["root"], capture_output=True, text=True).stdout


def project_files(proj):
    """(published, tracked): files git publishes for this project, and those on GitHub."""
    args = ["ls-files", "-z", "--cached"] + (["--others", "--exclude-standard"] if proj["untracked"] else [])
    if proj.get("subdir"):
        args += ["--", proj["subdir"]]
    files = sorted({p for p in git(proj, *args).split("\0") if p and (proj["root"] / p).is_file()})
    files = [p for p in files if not p.startswith("site/") and "__pycache__" not in p]
    tracked = set(p for p in git(proj, "ls-files", "-z", "--cached").split("\0") if p)
    return files, tracked


# ---------------------------------------------------------------- live demos
# Browser apps served as-is under dist/demo/<id>/, exported from a fixed commit of their own repo so the
# page shows exactly what the write-up describes. Only the files the app imports are copied (three.js is
# vendored there at 17 MB; the scene needs ~2.5 MB of it).
DEMOS = [
    {"id": "pagoda", "root": HOME / "code/pi-test", "commit": "2e001bf", "repo": "kr4ckhe4d/qwen3.8-27B-q8-pagoda",
     "entry": ["index.html", "src/main.js"],
     "imports": {"three": "vendor/three/build/three.module.js", "three/addons/": "vendor/three/examples/jsm/"},
     "stats": "benchmarks/pi-pagoda/run-stats.json"},
    # the worker is started with new URL("./worker.js", import.meta.url), not an import, so it is an entry too
    {"id": "boids", "root": HOME / "code/pi-bonsai-test", "commit": "a0a67dc", "repo": "kr4ckhe4d/ternary-bonsai-2.5-27B-q2-boids",
     "entry": ["index.html", "src/main.js", "src/worker.js"], "imports": {},
     "stats": "benchmarks/pi-bonsai-boids/run-stats.json"},
    {"id": "coast-road", "root": HOME / "code/pi-hill-drive", "commit": "d886163", "repo": "kr4ckhe4d/qwen4-35B-A3B-q6-coast-road",
     "entry": ["index.html", "src/main.js"],
     "imports": {"three": "vendor/three/build/three.module.js", "three/addons/": "vendor/three/jsm/"},
     "stats": "benchmarks/pi-coast-road/run-stats.json"},
    {"id": "lanka-village", "root": HOME / "code/pi-lanka-village", "commit": "adaf3d4", "repo": "kr4ckhe4d/qwen4-35B-A3B-q6-lanka-village",
     "entry": ["index.html", "src/main.js"],
     "imports": {"three": "vendor/three/build/three.module.js", "three/addons/": "vendor/three/jsm/"},
     "stats": "benchmarks/pi-lanka-village/run-stats.json"},
    {"id": "airport", "root": HOME / "code/pi-airport-diorama", "commit": "abe074c", "repo": "kr4ckhe4d/qwen4-35B-A3B-q6-airport-diorama",
     "entry": ["index.html", "src/main.js"],
     "imports": {"three": "vendor/three/build/three.module.js", "three/addons/": "vendor/three/examples/jsm/"},
     "stats": "benchmarks/pi-airport-diorama/run-stats.json"},
    # not an export of another repo: the viewer is site/warrior/, its model site/media/warrior/; only three.js comes from pi-test
    {"id": "warrior", "root": HOME / "code/pi-test", "commit": "2e001bf", "local": SITE / "warrior",
     "entry": ["index.html", "main.js", "physics.js", "hair.js", "vendor/three/LICENSE"],
     "imports": {"three": "vendor/three/build/three.module.js", "three/addons/": "vendor/three/examples/jsm/"}},
    # the same kind of page for any figure made by character-maker/; index.html?c=NAME, models in site/media/characters/NAME/
    {"id": "characters", "root": HOME / "code/pi-test", "commit": "2e001bf", "local": ROOT / "character-maker/viewer", "data_at": "/media/characters/",
     "entry": ["index.html", "main.js", "cloth.js", "hair.js", "vendor/three/LICENSE"],
     "imports": {"three": "vendor/three/build/three.module.js", "three/addons/": "vendor/three/examples/jsm/"}},
]
IMPORT_RE = re.compile(r"""(?:\bimport|\bexport)\s[^'"]*?\sfrom\s*['"]([^'"]+)['"]|\bimport\s*['"]([^'"]+)['"]|\bimport\(\s*['"]([^'"]+)['"]\s*\)""")


def export_demo(demo):
    """Copy a demo's entry files plus everything they import (transitively) into dist/demo/<id>/."""
    out = DIST / "demo" / demo["id"]
    show = lambda path: subprocess.run(["git", "show", f"{demo['commit']}:{path}"], cwd=demo["root"],
                                       capture_output=True, check=True).stdout
    git_show = show
    if demo.get("local"):   # the page's own files from this repo, libraries from the commit
        show = lambda path: (demo["local"] / path).read_bytes() if (demo["local"] / path).is_file() else git_show(path)
    todo, seen = list(demo["entry"]), set()
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        data = show(path)
        if path == "index.html" and demo.get("data_at"):   # where this page finds its models
            assert b"<body>" in data
            data = data.replace(b"<body>", f'<body data-at="{demo["data_at"]}">'.encode(), 1)
        (out / path).parent.mkdir(parents=True, exist_ok=True)
        (out / path).write_bytes(data)
        if not path.endswith(".js"):
            continue
        for m in IMPORT_RE.finditer(data.decode("utf-8", "replace")):
            spec = next(g for g in m.groups() if g)
            if spec in demo["imports"]:
                target = demo["imports"][spec]
            elif any(spec.startswith(k) for k in demo["imports"] if k.endswith("/")):
                k = next(k for k in demo["imports"] if k.endswith("/") and spec.startswith(k))
                target = demo["imports"][k] + spec[len(k):]
            elif spec.startswith("."):
                target = os.path.normpath(os.path.join(os.path.dirname(path), spec))
            else:
                continue  # bare specifier with no mapping: the browser would fail too
            todo.append(target)
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    stats = json.loads((ROOT / demo["stats"]).read_text()) if demo.get("stats") and (ROOT / demo["stats"]).exists() else None
    return {"id": demo["id"], "url": f"/demo/{demo['id']}/index.html", "commit": demo["commit"], "repo": demo.get("repo"), "files": len(seen),
            "bytes": size, "stats": stats}


# ---------------------------------------------------------------- markdown
def slugify_heading(text):
    s = text.strip().lower()
    s = re.sub(r"[^\w\- ]", "", s)
    return s.replace(" ", "-")


def doc_slug(path):
    """path is the site path (project prefix included)."""
    if path == "README.md":
        return "readme"
    return re.sub(r"[^a-z0-9]+", "-", path[:-3].lower()).strip("-")


def inline_text(tok):
    if tok.children is None:
        return tok.content
    # a line break in the source is a space to the reader: without it the words around it run together in the search and in link previews
    return "".join(" " if c.type in ("softbreak", "hardbreak") else c.content for c in tok.children if c.type in ("text", "code_inline", "softbreak", "hardbreak"))


def render_doc(proj, rel, doc_slugs, fileset, dirset, tracked):
    path = proj["prefix"] + rel
    src = (proj["root"] / rel).read_text(encoding="utf-8", errors="replace")
    gh = f"https://github.com/{proj['repo']}"
    md = MarkdownIt("commonmark", {"html": True, "linkify": False, "typographer": False})
    md.enable(["table", "strikethrough"])
    tokens = md.parse(src)
    base = str(Path(rel).parent)
    base = "" if base == "." else base
    slug = doc_slug(path)
    links = set()

    def rewrite(href):
        if not href or re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I):
            return href, True
        if href.startswith("#"):
            return f"/doc/{slug}/{href[1:]}", False
        target, _, anchor = href.partition("#")
        target = unquote(target)  # "loop%20templates/..." -> the path on disk
        norm = str(Path(base, target)) if base else target
        norm = re.sub(r"/+$", "", str(Path(norm)))
        while "/../" in "/" + norm:
            norm = re.sub(r"(^|/)[^/]+/\.\.(/|$)", r"\1", norm, count=1)
        if norm.startswith("../"):
            return href, True
        sp = proj["prefix"] + norm
        if sp in doc_slugs:
            return f"/doc/{doc_slugs[sp]}" + (f"/{anchor}" if anchor else ""), False
        if proj["id"] == "bench" and norm.startswith("benchmarks/"):
            links.add(norm.split("/")[1])
        if sp in fileset and sp.endswith(".mp4"):
            return f"/media/{sp}", False
        if sp in fileset:
            return f"/files/{sp}", False
        if sp in dirset:
            return f"/files/{sp}/", False
        if norm in tracked:   # in the repo but not mirrored here: send it to GitHub
            return f"{gh}/blob/{proj['branch']}/{norm}" + (f"#{anchor}" if anchor else ""), True
        if any(t.startswith(norm + "/") for t in tracked):
            return f"{gh}/tree/{proj['branch']}/{norm}", True
        return href, True

    toc, sections, used = [], [], {}
    cur = {"id": "", "title": Path(path).stem, "level": 1, "text": []}
    title = None
    for i, t in enumerate(tokens):
        if t.type == "heading_open":
            text = inline_text(tokens[i + 1])
            hid = slugify_heading(text) or "section"
            n = used.get(hid, 0)
            used[hid] = n + 1
            if n:
                hid = f"{hid}-{n}"
            t.attrSet("id", hid)
            level = int(t.tag[1])
            if level == 1 and title is None:
                title = text
            if level in (2, 3, 4):
                toc.append({"id": hid, "title": text, "level": level})
            sections.append(cur)
            cur = {"id": hid, "title": text, "level": level, "text": []}
        elif t.type == "inline":
            if not (i > 0 and tokens[i - 1].type == "heading_open"):
                cur["text"].append(inline_text(t))
            for c in t.children or []:
                if c.type == "link_open":
                    new, ext = rewrite(c.attrGet("href"))
                    c.attrSet("href", new)
                    if ext:
                        c.attrSet("target", "_blank")
                        c.attrSet("rel", "noopener")
                elif c.type == "image":
                    srcp = c.attrGet("src")
                    if srcp and not re.match(r"^[a-z]+:", srcp):
                        srcp = unquote(srcp)
                        norm = str(Path(base, srcp)) if base else srcp
                        if proj["prefix"] + norm in fileset:
                            c.attrSet("src", f"/raw/{proj['prefix']}{norm}")
                        else:
                            c.attrSet("src", f"https://raw.githubusercontent.com/{proj['repo']}/{proj['branch']}/{norm}")
        elif t.type in ("fence", "code_block"):
            cur["text"].append(t.content[:1500])
    sections.append(cur)

    html = md.renderer.render(tokens, md.options, {})
    # wrap tables so they scroll on narrow screens
    html = html.replace("<table>", '<div class="tbl"><table>').replace("</table>", "</table></div>")
    # a picture that links to an .mp4 (what GitHub shows) becomes a player here
    html = re.sub(r'<a href="(/media/[^"]+[.]mp4)"><img src="([^"]+)" alt="([^"]*)"[^>]*></a>',
                  r'<video src="\1" poster="\2" aria-label="\3" controls playsinline preload="none"></video>', html)
    words = len(re.findall(r"\w+", src))
    secs = []
    for s in sections:
        txt = re.sub(r"\s+", " ", " ".join(s["text"])).strip()
        if txt or s["id"]:
            secs.append({"id": s["id"], "title": s["title"], "level": s["level"], "text": txt[:8000]})
    return {
        "slug": slug, "path": path, "title": title or path, "html": html, "toc": toc,
        "words": words, "sections": secs, "links": sorted(links), "project": proj["id"],
        "gh": f"{gh}/blob/{proj['branch']}/{rel}" if rel in tracked else None,
    }


# ---------------------------------------------------------------- probe parsers
HDR = re.compile(r"^#\s*([a-z][a-z ]*?)\s*:\s*(.*)$")


def header(text):
    h = {}
    for line in text.splitlines()[:14]:
        m = HDR.match(line)
        if m and m.group(1) not in h:
            h[m.group(1).strip()] = m.group(2).strip()
    return h


def build_of(h):
    m = re.search(r"build (\d+)", h.get("host", "") + " " + h.get("build", ""))
    return int(m.group(1)) if m else None


def parse_code_quality(text):
    m = re.search(r"^(\S+): (\d+)/(\d+) checks pass \(([\d.]+)%\) \| (\d+)/(\d+) tasks fully clean",
                  text, re.M)
    if not m:
        return None
    tasks = []
    for tm in re.finditer(r"^\s{2}(\w+)\s+(\d+)/(\d+)\s+(clean|missed: ([^\[\n]*?))(?:\s+\[(.*)\])?\s*$", text, re.M):
        tasks.append({"task": tm.group(1), "pass": int(tm.group(2)), "total": int(tm.group(3)),
                      "missed": [x.strip() for x in (tm.group(5) or "").split(",") if x.strip()],
                      "note": tm.group(6)})
    # keep the last block of per-task rows (files may hold several attempts)
    seen, uniq = set(), []
    for t in reversed(tasks):
        if t["task"] not in seen:
            seen.add(t["task"])
            uniq.append(t)
    return {"label": m.group(1), "pass": int(m.group(2)), "total": int(m.group(3)),
            "clean": int(m.group(5)), "ntasks": int(m.group(6)), "tasks": list(reversed(uniq))}


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def parse_throughput(text):
    tg = [float(x) for x in re.findall(r"tg\s+([\d.]+) tok/s", text)]
    pp = [float(x) for x in re.findall(r"\bpp\s+([\d.]+) tok/s", text)]
    pp += [float(x) for x in re.findall(r"prompt\s+\d+ tok @\s+([\d.]+) tok/s", text)]
    draft = re.findall(r"draft (\d+)/(\d+)", text)
    vram = re.search(r"VRAM (\d+) MiB", text)
    note = re.search(r"^# NOTE: (.*)$", text, re.M)
    if not tg:
        return None
    return {"note": note.group(1).strip() if note else None, "tg": round(mean(tg), 2), "tg_runs": tg,
            "pp": round(mean(pp[1:] if len(pp) > 1 else pp), 1) if pp else None,
            "draft": round(100 * sum(int(a) for a, _ in draft) / sum(int(b) for _, b in draft), 1) if draft else None,
            "vram": int(vram.group(1)) if vram else None}


def parse_kld(text):
    def g(pat):
        m = re.search(pat, text, re.M)
        return float(m.group(1)) if m else None
    k = g(r"^Mean\s+KLD:\s+(-?[\d.]+)")
    if k is None:
        return None
    return {"kld": k, "kld99": g(r"^99\.0%\s+KLD:\s+([\d.]+)"), "median": g(r"^Median\s+KLD:\s+([\d.]+)"),
            "same_top": g(r"^Same top p:\s+([\d.]+)"), "rms_dp": g(r"^RMS Δp\s+:\s+([\d.]+)"),
            "ppl_ratio": g(r"^Mean PPL\(Q\)/PPL\(base\)\s+:\s+([\d.]+)"), "ppl": g(r"^Mean PPL\(Q\)\s+:\s+([\d.]+)")}


# chat-kld.py labels -> the benchmarks/ folder of the same file, so a row joins
# its model. The method (top-100 approximation on the reference model's own
# chat answers) reads differently from kld-test.sh, so these rows get ref
# "chat" and are never mixed into the wikitext "bf16"/"q8_0" comparisons.
CHAT_KLD_MODELS = {
    "gemma4-UD-Q4_K_M": "gemma-4-26B-A4B-UD-Q4_K_M",
    "qwen3.8-UD-IQ4_XS-v3": "qwen3.8-27B-UD-IQ4_XS-v3",
    "gemma4-12B-Q8_0": "gemma-4-12B-it-Q8_0",
    "gemma4-12B-QAT-Q4_0": "gemma-4-12B-it-qat-Q4_0",
    "qwen4-Q8_0": "qwen4-35B-A3B-Q8_0",
    "qwen4-UD-Q6_K_XL": "qwen4-35B-A3B-UD-Q6_K_XL",
    "qwen4-UD-IQ4_XS": "qwen4-35B-A3B-UD-IQ4_XS",
    "qwen4-radiance-IQ6R": "qwen4-35B-A3B-radiance-IQ6R",
    "qwen4-radiance-IQ8R": "qwen4-35B-A3B-radiance-IQ8R",
    "qwen4-radiance-IQ8R-2.13": "qwen4-35B-A3B-radiance-IQ8R-2.13",
    "qwen4-radiance-IQ6R-2.9": "qwen4-35B-A3B-radiance-IQ6R-2.9",
    "qwen4-radiance-IQ6R-2.9-hc-e4m3": "qwen4-35B-A3B-radiance-IQ6R-2.9-hc-e4m3",
    "qwen4-radiance-IQ6R-2.13": "qwen4-35B-A3B-radiance-IQ6R-2.13",
    "qwen4-radiance-IQ5R-V4": "qwen4-35B-A3B-radiance-IQ5R-V4",
    "huihui-qwen4-radiance-IQ8R": "huihui-qwen4-35B-A3B-abliterated-radiance-IQ8R",
    "huihui-qwen4-radiance-IQ6R": "huihui-qwen4-35B-A3B-abliterated-radiance-IQ6R",
    "inkling-UD-Q8_K_XL": "inkling-2-mini-UD-Q8_K_XL",
    "inkling-radiance-IQ4R-V4": "inkling-2-mini-radiance-IQ4R-V4",
    "inkling-radiance-i8-pr586": "inkling-2-mini-radiance-i8-pr586",
    "inkling-radiance-i8-u6e": "inkling-2-mini-radiance-i8-u6e",
    "inkling-radiance-i8-u6e-2.13": "inkling-2-mini-radiance-i8-u6e-2.13",
    "gemma4-12B-radiance-i8g": "gemma-4-12B-it-radiance-i8g",
    "gemma4-12B-radiance-i8g-2.13": "gemma-4-12B-it-radiance-i8g-2.13",
    "gemma4-12B-radiance-bf16": "gemma-4-12B-it-radiance-bf16",
    "qwen3.8-27B-Q8_0-llama": "qwen3.8-27B-Q8_0",
    "qwen3.8-27B-radiance-iq8r": "qwen3.8-27B-radiance-IQ8R",
    "qwen3.8-27B-radiance-iq8r-tp2": "qwen3.8-27B-radiance-IQ8R-tp2",
    "qwen3.8-27B-radiance-iq8r-tp2-i8kv": "qwen3.8-27B-radiance-IQ8R-tp2-i8kv",
    "huihui-qwen3.8-UD-Q6_K_XL": "huihui-qwen3.8-27B-abliterated-UD-Q6_K_XL",
    "huihui-qwen3.8-radiance-iq8r-rtn": "huihui-qwen3.8-27B-abliterated-radiance-IQ8R-rtn",
    "huihui-inkling-Q8_0": "huihui-inkling-2-mini-abliterated-Q8_0",
    "huihui-inkling-radiance-i8-u6e": "huihui-inkling-2-mini-abliterated-radiance-i8-u6e",
    "huihui-inkling-radiance-i8-u6e-2.13": "huihui-inkling-2-mini-abliterated-radiance-i8-u6e-2.13",
    "glimmer-unc-Q4_K_M": "glimmer-1.5-uncensored-Q4_K_M",
    "glimmer-unc-radiance-W4A8": "glimmer-1.5-uncensored-radiance-W4A8",
    "glimmer-unc-radiance-W4A8-i8head": "glimmer-1.5-uncensored-radiance-W4A8-i8head",
    "glimmer-unc-radiance-IQ8R": "glimmer-1.5-uncensored-radiance-IQ8R",
    "glimmer-unc-radiance-IQ4R-V4": "glimmer-1.5-uncensored-radiance-IQ4R-V4",
    "glimmer-unc-radiance-IQ4R-V4-i8head": "glimmer-1.5-uncensored-radiance-IQ4R-V4-i8head",
    "glimmer-unc-radiance-IQ4R-V4-i8head-tp2-release": "glimmer-1.5-uncensored-radiance-IQ4R-V4-i8head-both-cards-as-released",
    "glimmer-unc-radiance-IQ4R-V4-i8head-tp2-fixed": "glimmer-1.5-uncensored-radiance-IQ4R-V4-i8head-both-cards-fixed",
    "huihui-glimmer-radiance-IQ4R-V4": "huihui-glimmer-1.5-abliterated-radiance-IQ4R-V4-attention-uncalibrated",   # the first build, not kept
    "huihui-glimmer-radiance-IQ4R-V4-attn": "huihui-glimmer-1.5-abliterated-radiance-IQ4R-V4",
    "cascade3-radiance-IQ8R": "cascade-3-radiance-IQ8R",
    "cascade3-radiance-W4I8": "cascade-3-radiance-W4I8",
    "cascade3-radiance-IQ4R-V4": "cascade-3-radiance-IQ4R-V4",
    "cascade3-radiance-IQ4R-V4-tp2": "cascade-3-radiance-IQ4R-V4-tp2",
    "cascade3-radiance-IQ6R": "cascade-3-radiance-IQ6R",
    "cascade3-radiance-IQ6R-tp2": "cascade-3-radiance-IQ6R-tp2",
    "cascade3-Q4_K_M": "cascade-3-Q4_K_M",
    "neutrino-2": "neutrino-2",
    "agnes-3.1-flash-radiance-IQ6R": "agnes-3.1-flash-radiance-IQ6R",
}


def parse_chat_kld(text):
    """One row per 'A vs B: N positions' block in chat-kld/results.txt."""
    out = []
    pat = re.compile(r"^(\S+) vs (\S+): (\d+) positions.*?\n"
                     r"\s+mean KLD \(top-(\d+) approx\) : ([\d.]+).*?\n"
                     r"\s+median KLD\s+: ([\d.]+)\n"
                     r"\s+99% KLD\s+: ([\d.]+)\n"
                     r"\s+same top-1\s+: ([\d.]+)%", re.M)
    for m in pat.finditer(text):
        test, base = m.group(1), m.group(2)
        out.append({"model": CHAT_KLD_MODELS.get(test, test), "ref": "chat", "base": base,
                    "positions": int(m.group(3)), "topk": int(m.group(4)), "kld": float(m.group(5)),
                    "median": float(m.group(6)), "kld99": float(m.group(7)),
                    "same_top": float(m.group(8)), "rms_dp": None, "ppl_ratio": None, "ppl": None})
    return out


def parse_cdn(text):
    m = re.search(r": (\d+)/(\d+) URLs resolve \((\d+)%\) \| (\d+)/(\d+) runs fully clean", text)
    if not m:
        return None
    return {"ok": int(m.group(1)), "total": int(m.group(2)), "pct": int(m.group(3)),
            "clean": int(m.group(4)), "runs": int(m.group(5))}


def parse_tools(text):
    s = re.search(r"^SINGLE\s*: calls=(\d+)", text, re.M)
    p = re.search(r"^PARALLEL\s*: calls=(\d+)", text, re.M)
    if not s and not p:
        return None
    ok = "1355528" in text and "PROBE-770487" in text
    return {"single": int(s.group(1)) if s else None, "parallel": int(p.group(1)) if p else None, "ok": ok}


def parse_fit(text):
    fits = [int(x) for x in re.findall(r"^ctx=(\d+)\s+model=", text, re.M)]
    return {"max_ctx": max(fits) if fits else None, "rows": len(fits)}


STRATA_ARMS = {
    "base": "defaults", "base-again": "defaults (repeat)", "adapt-async": "--adapt-async 1",
    "pipeline-w2": "--pipeline-windows 2", "split-own": "STRATA_SPLIT_OWN=1",
    "stage-trim": "STRATA_STAGE_TRIM=1, split 33", "spec3": "--spec 3", "spec5": "--spec 5",
    "spec6": "--spec 6", "pw2+trim": "pipeline-windows 2 + stage trim",
    "pw2+trim+spec5": "pw2 + trim + --spec 5", "both-tuned": "both cards, tuned",
    "r9700-alone": "R9700 alone", "both-tuned-again": "both cards, tuned (repeat)",
}


def parse_strata(fileset):
    """Strata writes JSON, not the llama.cpp probe text files."""
    out = {"tuning": [], "cards": [], "modes": [], "adapt": []}
    for name, key in (("benchmarks/strata-tuning/results.json", "tuning"),
                      ("benchmarks/strata-tuning/one-vs-two.json", "cards")):
        if name not in fileset:
            continue
        for arm, r in json.loads((ROOT / name).read_text()).items():
            d = r.get("decode_per_prompt") or []
            out[key].append({"arm": arm, "label": STRATA_ARMS.get(arm, arm), "path": name,
                             "prefill": r.get("prefill_tok_s"), "decode": r.get("decode_tok_s"),
                             "code": d[:3], "prose": d[3:6], "load_s": r.get("load_s"),
                             "hit": round(sum(r["hit"]) / len(r["hit"]), 2) if r.get("hit") else None})
    name = "benchmarks/strata-expert-modes/results.json"
    if name in fileset:
        for prof, doms in json.loads((ROOT / name).read_text()).items():
            for dom, runs in doms.items():
                g = sum(x["gen_tokens"] for x in runs)
                out["modes"].append({"profile": prof, "domain": dom, "path": name,
                                     "tok_s": round(g / sum(x["gen_ms"] for x in runs) * 1000, 1),
                                     "hit": round(100 * sum(x["hits"] for x in runs) / sum(x["lookups"] for x in runs), 1),
                                     "ssd_mb": round(sum(x["ssd_mb"] for x in runs) / len(runs), 1)})
    name = "benchmarks/strata-expert-modes/results-adapt.json"
    if name in fileset:
        for seq, runs in json.loads((ROOT / name).read_text()).items():
            out["adapt"].append({"seq": seq, "path": name, "runs": [
                {"i": i + 1, "domain": x.get("domain"), "tok_s": x["tok_s"],
                 "hit": round(100 * x["hits"] / x["lookups"], 1)} for i, x in enumerate(runs)]})
    return out


DM_RUNS = [  # (file, title, card) -- speed-run JSONL written by the dense-moe harnesses
    ("experiments/results/mtp/mtp_tune_gpu1.jsonl", "MTP tuning, Qwen3.5-9B", "R9700"),
    ("experiments/results/mtp/mtp_tune_gpu0.jsonl", "MTP tuning, Qwen3.5-9B", "RX 9070 XT"),
    ("experiments/results/mtp/mtp_edit_gpu1.jsonl", "Editing prompts: MTP + n-gram, 9B", "R9700"),
    ("experiments/results/mtp/mtp_longctx_gpu1.jsonl", "Long context, MTP, 9B", "R9700"),
    ("experiments/results/mtp/mtp_concurrency_gpu1.jsonl", "Concurrent users, MTP, 9B", "R9700"),
    ("experiments/results/fast27b/drafters_gpu1.jsonl", "27B drafters: MTP vs DFlash2 (stock llama.cpp)", "R9700"),
    ("experiments/results/fast27b/drafters_mmvq_gpu1.jsonl", "27B drafters with the RDNA4 MMVQ patch", "R9700"),
    ("experiments/results/dflash/nine_gpu1.jsonl", "9B: DFlash drafter vs MTP", "R9700"),
    ("experiments/results/dflash/nine_gpu0.jsonl", "9B: DFlash drafter vs MTP", "RX 9070 XT"),
    ("experiments/results/dflash/sampling_gpu1.jsonl", "Drafters with sampling (temp 0.7-1.0), 9B and 27B", "R9700"),
    ("experiments/results/dflash/longctx_gpu1.jsonl", "Drafters at long context, 9B and 27B", "R9700"),
    ("experiments/results/dflash/concurrency_gpu1.jsonl", "27B drafters, 4 concurrent users", "R9700"),
    ("experiments/results/dflash/edit_gpu1.jsonl", "27B editing: DFlash + n-gram", "R9700"),
    ("experiments/results/offload/offload_mtp_gpu0.jsonl", "Partly in RAM: MTP on and off", "RX 9070 XT"),
    ("experiments/results/offload/offload_dflash_gpu0.jsonl", "Partly in RAM: DFlash vs MTP", "RX 9070 XT"),
]


def _cfg_label(c, temp, bin_tag):
    parts = [str(c.get("quant", "?")).replace("Qwen3.5-", "").replace("Qwen3.8-", "")]
    spec = c.get("spec", "none")
    parts.append("plain" if spec == "none" else spec)
    if c.get("n_max") is not None:
        parts.append(f"n={c['n_max']}")
    for k in ("n_min", "p_min"):
        if c.get(k):
            parts.append(f"{k}={c[k]}")
    for k, lab in (("budget_gib", "GiB"), ("ngl", "ngl"), ("ctx", "ctx"), ("np", "np")):
        if c.get(k) is not None:
            v = c[k]
            parts.append(f"{v // 1024}K ctx" if k == "ctx" else f"{v} {lab}" if k == "budget_gib" else f"{lab} {v}")
    ex = c.get("extra") or []
    ex = [Path(x).stem.replace("Qwen3.8-", "").replace("Qwen3.5-", "") if "/" in x else x for x in ex if x not in ("-md",)]
    if ex:
        parts.append(" ".join(ex))
    if temp:
        parts.append(f"t={temp}")
    if bin_tag:
        parts.append(bin_tag)
    return " · ".join(parts)


def parse_densemoe(root):
    R = root / "experiments/results"
    out = {}
    if not R.exists():
        return out
    rd = lambda f: json.loads((R / f).read_text())
    src = lambda f: "dense-moe/experiments/results/" + f
    try:
        out["quants"] = {"path": src("gguf/summary.json"), "rows": rd("gguf/summary.json")}
    except Exception as e:  # noqa: BLE001 -- one missing file shouldn't sink the build
        print("dense-moe quants:", e, file=sys.stderr)
    for key, f in (("oracle", "oracle_e2e.json"), ("phase3", "phase3/e2e_kld_val.json"),
                   ("sparse", "gguf/sparse_kld_val.json")):
        if (R / f).exists():
            out[key] = {"path": src(f), "rows": rd(f)["results"]}
    kern = []
    for f, card in (("kernel_latency_9070xt.json", "RX 9070 XT"), ("kernel_latency_r9700.json", "R9700")):
        if (R / f).exists():
            for r in rd(f)["decode"]:
                kern.append({"card": card, "path": r["path"], "E": r["E"], "k": r["k"], "graph": r["graph"],
                             "us": round(r["us_per_layer_median"], 1), "gbps": round(r.get("effective_GBps") or 0, 1),
                             "src": src(f)})
    out["kernel"] = kern
    off = []
    for f in ("offload/offload_9b_gpu0.jsonl", "offload/offload_27b_gpu0.jsonl"):
        if (R / f).exists():
            for line in (R / f).read_text().splitlines():
                r = json.loads(line)
                if r.get("tg128") is not None:
                    off.append({"model": r["model"], "strategy": r["strategy"], "budget": r["budget_gib"],
                                "tg": round(r["tg128"], 2), "pp": round(r.get("pp512") or 0, 1),
                                "ram_gib": round((r.get("cpu_read_bytes") or 0) / 2**30, 2), "src": src(f)})
    out["offload"] = off
    runs = []
    for f, title, card in DM_RUNS:
        fp = root / f
        if not fp.exists():
            continue
        recs = [json.loads(l) for l in fp.read_text().splitlines() if l.strip()]
        bins = {r["config"].get("bin") for r in recs}
        groups = {}
        for r in recs:
            c = {k: v for k, v in r["config"].items() if k not in ("model_path", "bin")}
            btag = Path(r["config"]["bin"]).parts[-2:] if len(bins) > 1 and r["config"].get("bin") else None
            btag = ("MMVQ patch" if "mmvq" in "/".join(btag) and "v6" in "/".join(btag) else "/".join(btag)) if btag else None
            key = json.dumps([c, r.get("temperature"), btag], sort_keys=True)
            g = groups.setdefault(key, {"label": _cfg_label(c, r.get("temperature"), btag), "tg": [], "prompts": {},
                                        "dn": 0, "da": 0, "spec": c.get("spec", "none")})
            if r.get("tg"):
                g["tg"].append(r["tg"])
                g["prompts"].setdefault(r.get("prompt", "?"), []).append(r["tg"])
            g["dn"] += r.get("draft_n") or 0
            g["da"] += r.get("draft_accepted") or 0
        cfgs = []
        for g in groups.values():
            if not g["tg"]:
                continue
            cfgs.append({"label": g["label"], "spec": g["spec"], "n": len(g["tg"]),
                         "hm": round(len(g["tg"]) / sum(1 / x for x in g["tg"]), 2),
                         "accept": round(100 * g["da"] / g["dn"], 1) if g["dn"] else None,
                         "prompts": {k: round(len(v) / sum(1 / x for x in v), 1) for k, v in g["prompts"].items()}})
        runs.append({"title": title, "card": card, "path": "dense-moe/" + f, "configs": cfgs})
    out["runs"] = runs
    # MTP head chain-tune (docs/mtp_chaintune.md): held-out expected acceptance per draft position and kind
    f = "experiments/results/mtp_chaintune/held_out.json"
    pub = os.environ.get("SITE_PREVIEW") or subprocess.run(
        ["git", "ls-files", "--error-unmatch", f], cwd=root, capture_output=True).returncode == 0
    if (root / f).exists() and pub:
        d = json.loads((root / f).read_text())
        last = lambda ev: ev[[k for k in ev if k != "eval init"][-1]]
        r1, r2 = d["modal"]["run1_soft"], d["modal"]["run2_hard"]
        series = [("stock head", r1["evals"]["eval init"]),
                  (f"soft targets, step {list(r1['evals'])[-1].split()[-1]}", last(r1["evals"])),
                  (f"hard targets, step {list(r2['evals'])[-1].split()[-1]}", last(r2["evals"]))]
        kinds = ["all"] + [k for k in series[0][1] if k not in ("all", "ce_all")]
        out["chaintune"] = {"path": "dense-moe/" + f, "kinds": kinds,
                            "series": [{"name": n, "by": {k: ev[k] for k in kinds}, "ce": ev.get("ce_all")}
                                       for n, ev in series]}
    # draft trees vs the chain (docs/mtp_tree.md): predicted tok/s from exact offline acceptance + verify timings
    f = "experiments/results/mtp_tree/speed.json"
    pub = os.environ.get("SITE_PREVIEW") or subprocess.run(
        ["git", "ls-files", "--error-unmatch", f], cwd=root, capture_output=True).returncode == 0
    if (root / f).exists() and pub:
        d = json.loads((root / f).read_text())
        names = {"q8-2card-stock": "Q8_0, two cards, stock", "q8-2card-fork": "Q8_0, two cards, RDNA fork",
                 "q6-r9700-stock": "UD-Q6_K_XL, R9700, stock", "q6-r9700-fork": "UD-Q6_K_XL, R9700, RDNA fork"}
        order = ["chat", "instruction", "json", "code", "math", "agent", "all"]
        out["tree"] = {"path": "dense-moe/" + f, "t_draft": d["t_draft_ms"], "setups": [
            {"name": names.get(k, k), "kinds": [{"kind": kk, **v[kk]} for kk in order if kk in v]}
            for k, v in d["setups"].items()]}
    # sparse attention at long context (docs/sparse_attention.md): KLD against full attention by cache rows
    # kept per query, per length and kind of text, for exact top-k, Quest and StreamingLLM; per-layer sweep at 120K
    f = "experiments/results/longctx_sparse/summary.json"
    pub = os.environ.get("SITE_PREVIEW") or subprocess.run(
        ["git", "ls-files", "--error-unmatch", f], cwd=root, capture_output=True).returncode == 0
    if (root / f).exists() and pub:
        d = json.loads((root / f).read_text())
        nat, top = d["natural"], str(max(d["lengths"]))
        by = lambda v: {"all": v["kld"], **v["by_kind"]}
        fams = [("oracle-layer", "exact top-k, one set per layer", 1), ("oracle-group", "exact top-k, one set per KV head", 3),
                ("quest16-layer", "Quest, 16-key pages", 2), ("stream", "StreamingLLM", 4)]
        series = []
        for key, name, c in fams:
            pts = []
            for cfg in d["configs"]:
                m = re.fullmatch(re.escape(key) + r"-(\d+)", cfg)
                if m:
                    pts.append({"b": int(m.group(1)), "by": {L: by(v) for L, v in nat[cfg].items()},
                                "top1": {L: v["top1"] for L, v in nat[cfg].items()},
                                "kept": d["kept"].get(cfg, {}).get("mass"),
                                "probes": {L: v["all"] for L, v in d["probes"]["identical"].get(cfg, {}).items()}})
            series.append({"name": name, "c": c, "pts": sorted(pts, key=lambda p: p["b"])})
        prof = d["profile"].get(top, {})
        out["sparse"] = {
            "path": "dense-moe/" + f, "lengths": d["lengths"], "series": series,
            "floor": {L: by(v) for L, v in nat["sdpa"].items()},
            # yardsticks measured in llama.cpp on wikitext: local-llm-benchmarks turboquant.md (KV) and README (weights)
            "refs": [{"y": 0.000744, "label": "q8_0 KV"}, {"y": 0.0020, "label": "UD-Q6_K"},
                     {"y": 0.0179, "label": "IQ4_XS"}],
            "layers": [{"layer": int(li), "by": by(v), "mass": prof.get(li, {}).get("top_layer_512")}
                       for li, v in sorted(d["layers"].items(), key=lambda kv: int(kv[0]))],
            "all512": nat["oracle-layer-512"][top]["kld"]}
        # run 2 (sections 7-12): the dropped tail estimated instead of dropped, against q8_0 and q4_0 KV
        # caches measured in the same harness; x = bytes one query reads per attention layer (share of f16)
        ft = "experiments/results/longctx_sparse/summary_tail.json"
        pubt = os.environ.get("SITE_PREVIEW") or subprocess.run(
            ["git", "ls-files", "--error-unmatch", ft], cwd=root, capture_output=True).returncode == 0
        if (root / ft).exists() and pubt:
            t = json.loads((root / ft).read_text())
            tn = t["natural"]

            def tail_pt(cfg, b, label=None):
                return {"cfg": cfg, "b": b, "label": label or f"{b // 1024}K",
                        "by": {L: by(v) for L, v in tn[cfg].items() if v},
                        "top1": {L: v["top1"] for L, v in tn[cfg].items() if v},
                        "read": {L: v for L, v in t["read"][cfg].items() if L != "selector"},
                        "sel": t["read"][cfg]["selector"],
                        "ratio": {L: v.get("tail_ratio") for L, v in tn[cfg].items() if v},
                        "probes": t["probes"].get(cfg, {})}
            tfams = [("oracle-group", "exact top-k, rest dropped", "s1"),
                     ("tailc16-group", "exact top-k + tail from page sums", "s2"),
                     ("sampu-group", "exact top-k + 1,024 sampled rows", "s3"),
                     ("mixq4-group", "q4_0 everywhere, top rows exact", "s4"),
                     ("pagec16-group", "whole pages by mean key + tail", "bad")]
            tseries = []
            for key, name, cls in tfams:
                pts = [tail_pt(cfg, int(m.group(1))) for cfg in t["configs"]
                       if (m := re.fullmatch(re.escape(key) + r"-(\d+)(?:-1024)?", cfg))]
                tseries.append({"name": name, "cls": cls, "line": True, "pts": sorted(pts, key=lambda p: p["b"])})
            # the two mixed-precision points nearly coincide at 120K: label the smaller budget on the left
            tseries[3]["pts"][0]["lpos"] = "left"
            tseries.append({"name": "KV cache quantized, every row", "cls": "muted", "line": False,
                            "pts": [tail_pt("kvq8", 0, "q8_0 KV"), tail_pt("kvq4", 0, "q4_0 KV")]})
            out["sparse"]["tail"] = {"path": "dense-moe/" + ft, "series": tseries}
            out["sparse"]["q8"] = {L: by(v) for L, v in tn["kvq8"].items()}
    # decode against context depth (benchmarks/depth_profile.py): mean of the tasks per config and depth
    f = "experiments/results/depth/depth.jsonl"
    published = os.environ.get("SITE_PREVIEW") or subprocess.run(
        ["git", "ls-files", "--error-unmatch", f], cwd=root, capture_output=True).returncode == 0
    if (root / f).exists() and published:
        cfgs = {}
        for line in (root / f).read_text().splitlines():
            r = json.loads(line)
            c = r["config"]
            if "depths" in c:  # a shortened repeat of another config
                continue
            ex = c.get("extra") or []
            g = cfgs.setdefault(c["name"], {
                "name": c["name"], "spec": c.get("spec", "none"), "kv": "q8_0" if "-ctk" in ex else "f16",
                "patched": "mmvq" in c.get("bin", ""), "model": r["model"], "vram": r["vram_peak_mib"], "by": {}})
            g["by"].setdefault(r["target_depth"], []).append(r)
        depth = []
        for g in cfgs.values():
            mean = lambda rs, k: sum(x[k] for x in rs) / len(rs)
            g["label"] = " · ".join(filter(None, ["plain" if g["spec"] == "none" else "MTP n=3", g["kv"] + " KV",
                                                  "attention patch" if g["name"].endswith("-fattn") else
                                                  "MMVQ patch" if g["patched"] else ""]))
            g["pts"] = [{"depth": round(mean(rs, "depth")), "tg": round(mean(rs, "tg"), 1),
                         "ms": round(mean(rs, "step_ms"), 1), "tps": round(mean(rs, "tok_per_step"), 2),
                         "pp": round(max(x["pp"] for x in rs))}
                        for _, rs in sorted(g.pop("by").items())]
            depth.append(g)
        out["depth"] = {"path": "dense-moe/" + f, "configs": depth}
    return out


def _num(cell):
    """First number in a findings cell: '**1,337 tok/s**' -> 1337, '78-82' -> 80, '~3,094 (75 fewer)' -> 3094,
    '286 / 849 = 34%' -> 34, '-' -> None.  Returns (value, approx)."""
    t = cell.replace("**", "").replace(",", "").strip()
    if not t or t in ("-", "—"):
        return None, False
    m = re.search(r"=\s*([\d.]+%?)\s*$", t)   # "286 / 849 = 34%": the result, not the operands
    if m:
        t = m.group(1)
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)", t)
    if m and not re.match(r"^\s*-", t):
        return (float(m.group(1)) + float(m.group(2))) / 2, True
    m = re.search(r"-?\d+(?:\.\d+)?", t)
    if not m:
        return None, False
    v = float(m.group(0))
    if re.search(r"\d\s*K\b", t[m.start():m.end() + 3]):
        v *= 1000
    return v, "~" in t


def parse_findings_tables(path):
    """Markdown tables of a findings log, with each cell's number pulled out."""
    sections, cur = [], None
    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    used = {}
    while i < len(lines):
        ln = lines[i]
        m = re.match(r"^(#{2,3})\s+(.*)$", ln)
        if m:
            title = m.group(2).strip()
            plain = re.sub(r"[`*]", "", title)
            hid = slugify_heading(plain) or "section"
            n = used.get(hid, 0); used[hid] = n + 1
            cur = {"title": plain, "id": hid if not n else f"{hid}-{n}", "tables": []}
            sections.append(cur)
        elif ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*:?-{3}", lines[i + 1]) and cur:
            split = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]
            head = split(ln)
            rows = []
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(split(lines[i]))
                i += 1
            # transposed tables: numeric header ("tokens checked | 1 | 2 | 3")
            if len(head) > 2 and all(_num(h)[0] is not None and re.fullmatch(r"[\d,.]+", h.replace("*", "")) for h in head[1:]):
                cols = [head[0]] + [r[0] for r in rows]
                rows = [[h] + [r[j] if j < len(r) else "" for r in rows] for j, h in enumerate(head) if j]
                head = cols
            # "a / b" columns whose cells are pairs become two columns
            j = 1
            while j < len(head):
                hp = [x.strip() for x in head[j].split("/")]
                if len(hp) == 2 and all(len(r) > j and r[j].count("/") == 1 and "=" not in r[j] for r in rows if r[j] not in ("-", "")):
                    tail = hp[1].split(" ", 1)[1] if " " in hp[1] else ""
                    base = hp[0].rsplit(" ", 1)[0] if " " in hp[0] else ""
                    h1 = f"{hp[0]} {tail}".strip() if tail else hp[0]
                    h2 = f"{base} {hp[1]}".strip() if base else hp[1]
                    head[j:j + 1] = [h1, h2]
                    for r in rows:
                        parts = r[j].split("/") if r[j].count("/") == 1 else [r[j], r[j]]
                        r[j:j + 1] = [parts[0].strip(), parts[1].strip()]
                    j += 2
                else:
                    j += 1
            # "count (ms)" columns: header "on the CPU (CPU ms)", cells "377 (87.8)" become two columns
            j = 1
            while j < len(head):
                hm = re.match(r"^(.+?)\s*\(([^()]+)\)$", head[j])
                vals = [r[j] for r in rows if j < len(r) and r[j] not in ("-", "")]
                if hm and vals and sum(1 for c in vals if re.search(r"\(\s*[\d.,]+\s*\)\s*$", c)) * 2 >= len(vals):
                    head[j:j + 1] = [hm.group(1).strip(), hm.group(2).strip()]
                    for r in rows:
                        cm = re.match(r"^(.*?)\s*\(\s*([\d.,]+)\s*\)\s*$", r[j]) if j < len(r) else None
                        r[j:j + 1] = [cm.group(1).strip() or "-", cm.group(2)] if cm else [r[j] if j < len(r) else "", "-"]
                    j += 2
                else:
                    j += 1
            # "a / b" rows ("output at 16K / 32K context": "82.1 / 72.7") become two rows
            out_rows = []
            for r in rows:
                lp = [x.strip() for x in r[0].split("/")]
                pairs = [c for c in r[1:] if c not in ("-", "")]
                if (len(lp) == 2 and any(c.count("/") == 1 for c in pairs)
                        and all(c.count("/") <= 1 and "=" not in c for c in pairs)):
                    pre = lp[0].rsplit(" ", 1)[0] if " " in lp[0] else ""
                    post = lp[1].split(" ", 1)[1] if " " in lp[1] else ""
                    names = [f"{lp[0]} {post}".strip(), f"{pre} {lp[1]}".strip()]
                    for side in (0, 1):
                        out_rows.append([names[side]] + [c.split("/")[side].strip() if c.count("/") == 1 else c for c in r[1:]])
                else:
                    out_rows.append(r)
            rows = out_rows
            cells = [[{"t": c, **dict(zip(("v", "a"), _num(c)))} if k else {"t": c} for k, c in enumerate(r)] for r in rows]
            numeric = [k for k in range(1, len(head))
                       if sum(1 for r in cells if k < len(r) and r[k].get("v") is not None) >= min(2, len(cells))
                       or (len(cells) == 1 and cells[0][k].get("v") is not None)]
            cur["tables"].append({"head": head, "rows": cells, "numeric": numeric})
            continue
        i += 1
    return [s for s in sections if s["tables"]]


# ---------------------------------------------------------------- main
# ---------------------------------------------------------------- crawlable routes
# The app routes on real paths. Each route listed here also gets a static
# dist/<route>/index.html with its own title, description and canonical (doc pages
# carry the rendered write-up), so a crawler sees the page without running app.js.
# nginx serves these, and falls back to index.html only for the route prefixes in
# deploy.sh; anything else is a real 404.
SITE_URL = "https://covfefe.au"
SITE_NAME = "RDNA4 LLM Research"
PAGES = [
    ("/models", "Models", "Every model measured on an RX 9070 XT + Radeon AI PRO R9700 with llama.cpp and ROCm: "
     "generation and prefill speed, VRAM fit, KL divergence, code quality and tool calling."),
    ("/code", "Code quality", "Code-quality probe for local LLMs: 50 differential checks against the Python stdlib, "
     "every run and every task, per model and quant."),
    ("/agent", "Agentic coding", "Agentic coding eval of local LLMs: 21 sandboxed bug-fix tasks with hidden tests, "
     "pass rates, false claims and wall time."),
    ("/kld", "Quant fidelity", "KL divergence of GGUF quants against BF16 and Q8_0 references: mean KLD, "
     "99th percentile and top-token agreement."),
    ("/strata", "Strata", "The Strata engine on two RDNA4 cards: Qwen3.8-Flash-Next expert caching, settings sweeps "
     "and comparisons with llama.cpp."),
    ("/densemoe", "Dense to MoE", "Can a dense Qwen3.5-9B be made sparse for faster local inference? Sparsity, "
     "offload and speed results, scored by KL divergence against BF16."),
    ("/strata-oss", "strata-oss", "strata-oss: gpt-oss-120b on one desktop PC, the most-routed experts in VRAM "
     "across two cards and the rest computed from RAM."),
    ("/photon", "PHOTON scout", "Fujitsu's PHOTON via the community rebuild on one R9700: speed, needle recall and "
     "document Q&A against full context, an ablation of where its answers come from, n-gram + MTP drafting and "
     "multi-stream decode for Qwen4."),
    ("/arc", "Arc B580", "llama.cpp on an Intel Arc B580 (12 GB): the same commit built twice and run with "
     "identical llama-bench arguments."),
    ("/pagoda", "Pagoda demo", "Qwen3.8-27B and the Pi coding agent built a Three.js pagoda garden unattended in "
     "12 hours. Run the scene and read the session stats."),
    ("/boids", "Boids demo", "Ternary-Bonsai-2.5-27B at 2 bits and the Pi coding agent built a Web Worker boids "
     "simulation unattended in 2.6 hours, and reviewed its own screenshots. Run it in your browser."),
    ("/coast-road", "Coast Road demo", "Qwen4-35B-A3B and the Pi coding agent built a Three.js drive through "
     "procedural hills to a lighthouse, unattended in 4.9 hours, checking its own screenshots. Run it in your browser."),
    ("/lanka-village", "Lanka Village demo", "Qwen4-35B-A3B and the Pi coding agent built a Sri Lankan dry-zone village, "
     "tank, dagoba and temple in Three.js, unattended in 5.3 hours. Run it in your browser."),
    ("/airport", "Airport diorama demo", "Qwen4-35B-A3B and the Pi coding agent built a miniature airport on a floating "
     "cutaway island in Three.js, with landings, takeoffs and a sunset/day toggle, unattended in 7 hours. Run it in your browser."),
    ("/warrior", "Masked warrior in 3D", "A masked warrior from one painting to a 3D figure you can turn in the browser, with a "
     "skeleton, an idle loop, and hair and cloth that react to turning and wind: TRELLIS.2 on a Radeon R9700, MPFB and Blender scripts."),
    ("/characters", "3D characters from one picture", "A viking, a desert traveller, a hunter and a masked warrior to turn around in "
     "the browser, each made from one picture by one command: TRELLIS.2 for the shape, a local Qwen4 for the decisions."),
    ("/projects", "Projects", "The research projects behind this site: local LLM benchmarks, dense-to-MoE "
     "conversion, Strata, strata-oss and PHOTON scout."),
]


def _blurb(doc):
    for s in doc["sections"]:
        if s["text"]:
            t = re.sub(r"[*_`#>|\[\]]", "", s["text"])
            t = re.sub(r"\s+", " ", t).strip()
            t = re.sub(r"([,;)])(?=[A-Za-z])", r"\1 ", t)   # wrapped source lines join without a space
            return t if len(t) <= 155 else t[:155].rsplit(" ", 1)[0] + "…"
    return f"{doc['title']}: a write-up from {SITE_NAME}."


def _git_dates(root, rel, run):
    """(first, last) commit dates of a path, or its mtime when it was never committed."""
    out = run("log", "--format=%cI", "--", rel).split()
    if out:
        return out[-1], out[0]
    p = root / rel
    files = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file()] if p.is_dir() else []
    if not files:
        return None, None
    t = datetime.fromtimestamp(max(f.stat().st_mtime for f in files), timezone.utc).isoformat(timespec="seconds")
    return t, t


def _model_card(m, measurements):
    """Headline numbers for a model page, picked the way app.js models() picks them."""
    tput = None
    for r in measurements["throughput"]:
        if r["model"] == m and r.get("folder") != "raw" and (tput is None or r["file"] == "throughput.txt") and not (tput or {}).get("served"):
            tput = r
    base = next((r for r in measurements["code"] if r["path"] == f"benchmarks/{m}/code-quality.txt"), None)
    kld = {r["ref"]: r for r in measurements["kld"] if r["model"] == m and r.get("folder") != "raw"}
    kld = kld.get("bf16") or kld.get("q8_0") or kld.get("chat")
    tools = next((r for r in measurements["tools"] if r["model"] == m), None)
    stats, desc = [], []
    if tput and tput.get("tg"):
        stats.append(f"{tput['tg']:.0f} tok/s")
        desc.append(f"{tput['tg']:.1f} tok/s generation" + (f", {tput['pp']:,.0f} tok/s prefill" if tput.get("pp") else ""))
        if tput.get("draft"):
            stats.append(f"MTP {tput['draft']:.0f}%")
            desc.append(f"{tput['draft']:.0f}% draft acceptance")
    if base:
        stats.append(f"code {base['pass']}/{base['total']}")
        desc.append(f"code quality {base['pass']}/{base['total']}")
    if kld:
        stats.append(f"KLD {kld['kld']:.4f}")
        desc.append(f"KL divergence {kld['kld']:.4f} vs " + {"bf16": "BF16", "q8_0": "Q8_0"}.get(kld["ref"], f"{kld.get('base')} (chat format)"))
    if tools:
        desc.append("tool calling " + ("clean" if tools.get("ok") else "broken"))
    title = f"{m} benchmark" + (f": {', '.join(stats[:2])}" if stats else "")
    d = (f"{m} measured with {'Radiance' if (tput or {}).get('engine') == 'radiance' or '-radiance-' in m else 'llama.cpp'} on an RX 9070 XT + Radeon AI PRO R9700"
         + (": " + ", ".join(desc) + "." if desc else ": throughput, VRAM fit and quality probes."))
    return title, d, stats


# ---------------------------------------------------------------- share images
OG_W, OG_H = 1200, 630
OG_FONT = "/usr/share/fonts/noto/NotoSans-{}.ttf"


def _og_image(path, title, eyebrow, stats, sub):
    from PIL import Image, ImageDraw, ImageFont
    font = lambda w, s: ImageFont.truetype(OG_FONT.format(w), s)
    img = Image.new("RGB", (OG_W, OG_H), "#0f1720")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, OG_W, 10], fill="#2a78d6")
    # logo: the site's four bars
    x0, y0 = 72, 64
    d.rounded_rectangle([x0, y0, x0 + 52, y0 + 52], 11, fill="#2a78d6")
    for i, (top, bot) in enumerate([(22, 37), (14, 37), (26, 37), (17, 37)]):
        x = x0 + 13 + i * 9
        d.line([x, y0 + top, x, y0 + bot], fill="white", width=5)
    d.text((x0 + 70, y0 + 8), SITE_NAME, font=font("Bold", 30), fill="#e6edf3")
    d.text((72, 160), eyebrow.upper(), font=font("Bold", 24), fill="#6ea8fe")

    def wrap(text, f, width, lines):
        words, out, cur = text.split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= width:
                cur = t
            else:
                if cur:
                    out.append(cur)
                cur = w
                while d.textlength(cur, font=f) > width:   # one unbreakable token (model names)
                    cut = len(cur)
                    while cut > 1 and d.textlength(cur[:cut], font=f) > width:
                        cut -= 1
                    hy = cur.rfind("-", 0, cut)
                    cut = hy + 1 if hy > cut // 2 else cut   # prefer breaking after a hyphen
                    out.append(cur[:cut]); cur = cur[cut:]
        if cur:
            out.append(cur)
        return out if len(out) <= lines else out[:lines - 1] + [out[lines - 1].rstrip(" ,.:;") + "…"]

    size = 64
    while True:
        tf = font("Bold", size)
        lines = wrap(title, tf, OG_W - 144, 3)
        if len(lines) <= 3 and not lines[-1].endswith("…") or size <= 40:
            break
        size -= 4
    y = 200
    for ln in lines:
        d.text((72, y), ln, font=tf, fill="white")
        y += int(size * 1.22)
    y += 18
    if stats:
        sf, x = font("Bold", 34), 72
        for s in stats[:4]:
            w = d.textlength(s, font=sf)
            if x + w + 40 > OG_W - 72:
                break
            d.rounded_rectangle([x, y, x + w + 40, y + 62], 14, fill="#1c2a3a", outline="#2a78d6", width=2)
            d.text((x + 20, y + 9), s, font=sf, fill="#e6edf3")
            x += w + 56
    elif sub:
        for ln in wrap(sub, font("Regular", 30), OG_W - 144, 2):
            d.text((72, y), ln, font=font("Regular", 30), fill="#9fb0c3")
            y += 40
    d.text((72, OG_H - 70), "covfefe.au", font=font("Bold", 28), fill="#6ea8fe")
    d.text((OG_W - 72, OG_H - 70), "RX 9070 XT + Radeon AI PRO R9700 · llama.cpp · ROCm",
           font=font("Regular", 24), fill="#9fb0c3", anchor="ra")
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, optimize=True)


# ---------------------------------------------------------------- route pages
def write_routes(docs, measurements):
    """Write every crawlable route; returns {route: full title} for the app."""
    from html import escape
    from urllib.parse import quote
    tpl = (DIST / "index.html").read_text(encoding="utf-8")
    default_desc = re.search(r'<meta name="description" content="([^"]*)">', tpl).group(1)
    proj = {p["id"]: p for p in PROJECTS}
    bench = proj["bench"]
    author = {"@type": "Person", "name": "kr4ckhe4d", "url": "https://github.com/kr4ckhe4d"}
    website = {"@type": "WebSite", "name": SITE_NAME, "url": SITE_URL + "/"}

    # (route, title, description, body, eyebrow, stats, first, last)
    routes = [("/", "", default_desc, None, "Measured local LLM benchmarks",
               ["llama.cpp", "ROCm", "KLD", "code quality"], None, None)]
    routes += [(r, t, d, None, "Results", [], None, None) for r, t, d in PAGES]
    for d in docs:
        p = proj[d["project"]]
        first, last = _git_dates(p["root"], d["path"][len(p["prefix"]):], lambda *a: git(p, *a))
        routes.append((f"/doc/{d['slug']}", d["title"], _blurb(d),
                       f'<div class="wrap"><article class="prose">{d["html"]}</article></div>',
                       f"Write-up · {d['path']}", [], first, last))
    names = {r["model"] for k in ("code", "throughput", "kld") for r in measurements[k] if r.get("folder") != "raw"}
    names |= {r["model"] for k in ("cdn", "tools", "fit", "depthsweep") for r in measurements.get(k, [])}
    for m in sorted(names):
        title, desc, stats = _model_card(m, measurements)
        first, last = (_git_dates(ROOT, f"benchmarks/{m}", lambda *a: git(bench, *a))
                       if (ROOT / "benchmarks" / m).is_dir() else (None, None))
        routes.append((f"/model/{m}", title, desc, None, "Model benchmark", stats, first, last))

    titles = {}
    for route, title, desc, body, eyebrow, stats, first, last in routes:
        full = f"{title} · {SITE_NAME}" if title else SITE_NAME
        titles[route] = full
        url = SITE_URL + quote(route)
        img = "home" if route == "/" else route.strip("/").replace("/", "--")
        img_url = f"{SITE_URL}/og/{quote(img)}.png"
        img_title = route[len("/model/"):] if route.startswith("/model/") else title   # chips carry the numbers
        _og_image(DIST / "og" / f"{img}.png", img_title or "Local LLMs on two RDNA4 GPUs, measured", eyebrow, stats, desc)
        if route == "/":
            ld = {"@context": "https://schema.org", **website, "description": desc, "author": author}
        elif route.startswith("/doc/"):
            ld = {"@context": "https://schema.org", "@type": "TechArticle", "headline": title[:110],
                  "description": desc, "url": url, "mainEntityOfPage": url, "image": img_url,
                  "author": author, "publisher": author, "isPartOf": website}
            if first:
                ld |= {"datePublished": first, "dateModified": last}
        else:
            ld = {"@context": "https://schema.org", "@type": "WebPage", "name": full, "description": desc,
                  "url": url, "isPartOf": website, **({"dateModified": last} if last else {})}
        head = (f'<link rel="canonical" href="{escape(url)}">\n'
                f'<meta property="og:type" content="{"article" if route.startswith("/doc/") else "website"}">\n'
                f'<meta property="og:site_name" content="{SITE_NAME}">\n'
                f'<meta property="og:title" content="{escape(full)}">\n'
                f'<meta property="og:description" content="{escape(desc)}">\n'
                f'<meta property="og:url" content="{escape(url)}">\n'
                f'<meta property="og:image" content="{escape(img_url)}">\n'
                f'<meta property="og:image:width" content="{OG_W}">\n'
                f'<meta property="og:image:height" content="{OG_H}">\n'
                f'<meta name="twitter:card" content="summary_large_image">\n'
                f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")}</script>\n')
        out = tpl.replace(f"<title>{SITE_NAME}</title>", f"<title>{escape(full)}</title>", 1)
        out = out.replace(f'<meta name="description" content="{default_desc}">',
                          f'<meta name="description" content="{escape(desc)}">', 1)
        out = out.replace("</head>", head + "</head>", 1)
        if body:
            out = out.replace('<div class="loading">Loading…</div>', body, 1)
        dst = DIST / route.lstrip("/") / "index.html" if route != "/" else DIST / "index.html"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(out, encoding="utf-8")

    nf = tpl.replace(f"<title>{SITE_NAME}</title>", f"<title>Not found · {SITE_NAME}</title>", 1)
    (DIST / "404.html").write_text(nf.replace("</head>", '<meta name="robots" content="noindex">\n</head>', 1),
                                   encoding="utf-8")
    urls = "".join(f"  <url><loc>{escape(SITE_URL + quote(r[0]))}</loc>"
                   + (f"<lastmod>{r[7]}</lastmod>" if r[7] else "") + "</url>\n" for r in routes)
    (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      f"{urls}</urlset>\n", encoding="utf-8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8")
    return titles


def main():
    # site path -> (project, repo-relative path); other projects live under their prefix
    entries, proj_docs, tracked_by = {}, {}, {}
    for proj in PROJECTS:
        if not (proj["root"] / ".git").exists():
            print(f"skip {proj['name']}: {proj['root']} not found", file=sys.stderr)
            continue
        files, tracked = project_files(proj)
        tracked_by[proj["id"]] = tracked
        for f in files:
            if proj["raw"](f) or proj["doc"](f):
                entries[proj["prefix"] + f] = (proj, f)
        proj_docs[proj["id"]] = sorted((f for f in files if proj["doc"](f)), key=proj["order"])
    fileset = set(entries)
    files = sorted(entries)
    dirset = set()
    for f in files:
        p = Path(f).parent
        while str(p) != ".":
            dirset.add(str(p))
            p = p.parent

    doc_slugs = {}
    for proj in PROJECTS:
        for rel in proj_docs.get(proj["id"], []):
            doc_slugs[proj["prefix"] + rel] = doc_slug(proj["prefix"] + rel)
    docs = [render_doc(proj, rel, doc_slugs, fileset, dirset, tracked_by[proj["id"]])
            for proj in PROJECTS for rel in proj_docs.get(proj["id"], [])]

    # files published as raw
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "raw").mkdir(parents=True)
    tree = []
    for f in files:
        proj, rel = entries[f]
        src = proj["root"] / rel
        ext = src.suffix.lower()
        size = src.stat().st_size
        if ext == ".mp4":   # clips shown on a write-up's page: under /media/, where nginx sends them as video
            (DIST / "media" / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, DIST / "media" / f)
        if ext not in TEXT_EXT and ext not in IMG_EXT:
            continue
        if ext in TEXT_EXT and size > MAX_TEXT:
            continue
        dst = DIST / "raw" / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        entry = {"p": f, "s": size, "m": int(src.stat().st_mtime)}
        if rel in tracked_by[proj["id"]]:
            entry["g"] = 1
        if ext in (".txt", ".log") and proj["id"] == "bench":
            h = header(src.read_text(errors="replace")[:3000])
            if h:
                entry["h"] = h
        tree.append(entry)

    # large media kept out of git (site/media/ is ignored): copied as-is to /media/
    media = ROOT / "site/media"
    if media.is_dir():
        shutil.copytree(media, DIST / "media", dirs_exist_ok=True)

    # probes, keyed by folder
    measurements = {"code": [], "throughput": [], "kld": [], "cdn": [], "tools": [], "fit": []}
    for e in tree:
        f = e["p"]
        if not f.startswith("benchmarks/") or not f.endswith(".txt"):
            continue
        rel = f[len("benchmarks/"):]
        parts = rel.split("/")
        text = (ROOT / f).read_text(errors="replace")
        h = e.get("h", {})
        folder = parts[0]
        if folder == "q8ref" and len(parts) > 2:
            model = parts[1]
        elif folder == "raw":
            model = "/".join(parts[:-1])
        else:
            model = folder
        common = {"path": f, "folder": folder, "model": model, "file": parts[-1],
                  "date": h.get("date", "")[:19], "flags": h.get("flags"), "ctx": h.get("ctx"),
                  "build": build_of(h), "gguf": h.get("model")}
        if len(parts) == 1:
            continue  # top-level probe outputs (claude-compat.txt etc.) aren't per-model
        cq = parse_code_quality(text) if "checks pass" in text else None
        if cq:
            measurements["code"].append({**common, **cq})
        name = parts[-1]
        if name.startswith("throughput"):
            r = parse_throughput(text)
            if r:
                measurements["throughput"].append({**common, **r})
        if name == "kld.txt" or (name.startswith("kld") and "Mean    KLD" in text and folder != "raw"):
            r = parse_kld(text)
            if r:
                ref = "q8_0" if folder == "q8ref" else ("bf16" if "bf16" in h.get("base", "").lower() else h.get("base", "?"))
                measurements["kld"].append({**common, **r, "ref": ref, "base": h.get("base")})
        if folder == "chat-kld" and name == "results.txt":
            for r in parse_chat_kld(text):
                measurements["kld"].append({**common, **r})
        if name.startswith("cdn-freshness"):
            r = parse_cdn(text)
            if r:
                measurements["cdn"].append({**common, **r})
        if name.startswith("tool-calling"):
            r = parse_tools(text)
            if r:
                measurements["tools"].append({**common, **r})
        if name == "fit.txt":
            r = parse_fit(text)
            if r["max_ctx"]:
                measurements["fit"].append({**common, **r})

    # what the router serves now, for a model whose folder also holds runs of older setups (Mistral 5 Nano: its llama.cpp preset,
    # a batch-size test, Radiance before 2026-12-24; Glimmer: the stock model on llama.cpp, removed; AtomicChat's was served until 2026-12-30): the headline number, and the
    # only one on the front page's chart. Qwen4's goes on the page that has its accuracy; qwen4-speed's two charts are there too (ALSO_ON)
    QWEN4_NOW = "qwen4-35B-A3B-radiance-IQ6R-2.13"
    ALSO_ON = {"benchmarks/qwen4-speed/run-bench": QWEN4_NOW, "benchmarks/qwen4-speed/run-long": QWEN4_NOW}
    HUIHUI_Q4 = "huihui-qwen4-35B-A3B-abliterated-radiance-IQ6R"   # the uncensored Qwen4's quicker setup (huihui-qwen4-speed); the IQ8R before it has its own page
    QWEN4_8BIT = "qwen4-35B-A3B-radiance-IQ8R-2.13"   # the regular Qwen4 at 8 bits since 2026-12-31 (qwen4-iq8r-speed): own drafter, Radiance 2.13.0; the setup before it has the page without -2.13
    HUIHUI_GL = "huihui-glimmer-1.5-abliterated-radiance-IQ4R-V4"   # took the place of AtomicChat's Glimmer (glimmer-1.5's page) on 2026-12-30
    # the three Qwen4 presets with their 512K window (qwen4-512k): page, label, file
    Q512 = {"qwen4-35B-A3B-radiance-iq6r-512k": (QWEN4_NOW, "qwen4-35B-A3B-iq6r", "qwen4-35b-a3b-iq6r-mtp-ple8.rad"),
            "qwen4-35B-A3B-radiance-iq8r-512k": (QWEN4_8BIT, "qwen4-35B-A3B-iq8r", "qwen4-35b-a3b-iq8r-mtp.rad"),
            "huihui-qwen4-35B-A3B-abliterated-radiance-iq6r-512k": (HUIHUI_Q4, "huihui-qwen4-35B-A3B-iq6r", "huihui-qwen4-35b-a3b-iq6r-mtp.rad")}
    served = {"mistral5-nano": "benchmarks/mistral5-nano/radiance/router-20261224/throughput.txt",
              "glimmer-1.5": "benchmarks/glimmer-uncensored-radiance/router-20261224/throughput.txt",
              HUIHUI_GL: "benchmarks/huihui-glimmer/radiance/router-20261230/throughput.txt",
              **{page: f"benchmarks/qwen4-512k/router-20261231/{p}/throughput.txt" for p, (page, _, _) in Q512.items()}}   # 512K since 2026-12-31
    # the presets that radiance-213 made quicker: page, label, file; their router checks are in router-20261225/PRESET
    R213 = {"inkling-2-mini-radiance-u6e-256k": ("inkling-2-mini-radiance-i8-u6e-2.13", "inkling-2-mini-u6e", "inkling2-mini-i8-u6e-dflash2-vl.rad"),
            "huihui-inkling-2-mini-abliterated-radiance-u6e-256k": ("huihui-inkling-2-mini-abliterated-radiance-i8-u6e-2.13", "huihui-inkling-2-mini-u6e", "huihui-inkling2-mini-u6e-dflash2-vl.rad"),
            "gemma4-12B-radiance-i8g-256k": ("gemma-4-12B-it-radiance-i8g-2.13", "gemma4-12B-i8g", "gemma4-12b-i8g.rad")}
    served.update({page: f"benchmarks/radiance-213/router-20261225/{p}/throughput.txt" for p, (page, _, _) in R213.items()})
    REPLACED = {("mistral5-nano", "iq8r"), ("qwen4-35B-A3B", "iq6r"), ("qwen4-35B-A3B", "iq8r"), ("huihui-qwen4-35B-A3B-abliterated", "iq8r"),   # presets of 2026-12-19 that a quicker setup replaced since
                ("inkling-2-mini", "u6e"), ("huihui-inkling-2-mini-abliterated", "u6e")}
    for r in measurements["throughput"]:
        if r["path"].startswith("benchmarks/glimmer-uncensored-radiance/"):   # its charts are on glimmer-1.5's page
            r.update(model="glimmer-1.5", engine="radiance", label="glimmer-1.5-uncensored-iq4r", gguf="glimmer-unc-iq4r-v4.rad with Meta's DFlash2 drafter")
        if r["path"].startswith("benchmarks/huihui-glimmer/radiance/"):
            r.update(model=HUIHUI_GL, engine="radiance", label="huihui-glimmer-1.5-iq4r", gguf="huihui-glimmer-iq4r-v4-attn.rad with Meta's DFlash2 drafter")
        if r["path"].startswith("benchmarks/qwen4-speed/"):
            r.update(model=QWEN4_NOW, engine="radiance", label="qwen4-35B-A3B-iq6r", gguf="qwen4-35b-a3b-iq6r-mtp-ple8.rad")
        if r["path"].startswith("benchmarks/qwen4-iq8r-speed/"):
            r.update(model=QWEN4_8BIT, engine="radiance", label="qwen4-35B-A3B-iq8r", gguf="qwen4-35b-a3b-iq8r-mtp.rad")
        if r["path"].startswith("benchmarks/huihui-qwen4-speed/"):
            r.update(model=HUIHUI_Q4, engine="radiance", label="huihui-qwen4-35B-A3B-iq6r", gguf="huihui-qwen4-35b-a3b-iq6r-mtp.rad")
        if r["path"] == "benchmarks/neutrino-2/throughput.txt":   # not on the router
            r.update(label="neutrino-2", gguf="neutrino-2-packed.gguf with its draft head, on llama.cpp with neutrino-2/faster.patch")
        m = re.match(r"benchmarks/radiance-213/router-20261225/([^/]+)/", r["path"])
        if m and m[1] in R213:
            r.update(zip(("model", "label", "gguf"), R213[m[1]]), engine="radiance")
        m = re.match(r"benchmarks/qwen4-512k/router-20261231/([^/]+)/", r["path"])
        if m and m[1] in Q512:
            r.update(zip(("model", "label", "gguf"), Q512[m[1]]), engine="radiance")
        if r["path"] == served.get(r["model"]):
            r.update(served=True, engine="radiance")
        # the router's other Radiance presets, same probe (radiance-256k.md); that folder's runs of the REPLACED ones are of their old setups
        m = re.match(r"benchmarks/radiance-256k/run-20261219-1817/throughput-(.+)-radiance-(.+)-256k[.]txt$", r["path"])
        if m and (m[1], m[2]) not in REPLACED:
            r.update(engine="radiance", label=f"{m[1].replace('-abliterated', '')}-{m[2]}")
        if m and m[1] == "huihui-qwen4-35B-A3B-abliterated":
            r["model"] = "huihui-qwen4-35B-A3B-abliterated-radiance-IQ8R"
    measurements["throughput"].sort(key=lambda r: not r.get("served"))   # first, so the pickers below keep it

    # speculative-decoding drafter sweeps: one JSON line per (config, task, run)
    measurements["spec"] = []
    for e in tree:
        f = e["p"]
        if not (f.startswith("benchmarks/") and f.endswith("/spec-sweep.jsonl")):
            continue
        agg = {}
        for line in (ROOT / f).read_text(errors="replace").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            a = agg.setdefault((r["label"], r["task"]), {"label": r["label"], "task": r["task"], "tg": [],
                                                          "draft_n": 0, "draft_acc": 0, "tau": r.get("tau_est")})
            a["tg"].append(r["tg"])
            a["draft_n"] += r.get("draft_n") or 0
            a["draft_acc"] += r.get("draft_acc") or 0
        rows = [{"label": a["label"], "task": a["task"], "tg": round(mean(a["tg"]), 2), "runs": len(a["tg"]),
                 "acc": round(100 * a["draft_acc"] / a["draft_n"], 1) if a["draft_n"] else None,
                 "tau": round(a["tau"], 2) if a["tau"] else None} for a in agg.values()]
        measurements["spec"].append({"path": f, "model": f.split("/")[1], "rows": rows})

    # context-depth sweeps (throughput-test.py --depth ... --json): one JSON line per run, mean per depth.
    # The matching depth-throughput.txt is deliberately not named throughput*.txt: parse_throughput would
    # average every depth into one number. needle-deep.txt / semantic-deep.txt beside it give recall.
    measurements["depthsweep"] = []
    for e in tree:
        f = e["p"]
        if not (f.startswith("benchmarks/") and f.endswith("/depth-throughput.jsonl")):
            continue
        folder = str(Path(f).parent)
        by = {}
        for line in (ROOT / f).read_text(errors="replace").splitlines():
            if line.strip():
                r = json.loads(line)
                by.setdefault(r["depth"], []).append(r)
        pts = []
        for d, rs in sorted(by.items()):
            dn, da = sum(r.get("draft_n") or 0 for r in rs), sum(r.get("draft_n_accepted") or 0 for r in rs)
            pts.append({"depth": round(mean([r["prompt_n"] for r in rs])),
                        "tg": round(mean([r["predicted_per_second"] for r in rs]), 2),
                        "pp": round(mean([r["prompt_per_second"] for r in rs]), 1),
                        "draft": round(100 * da / dn, 1) if dn else None, "runs": len(rs)})
        txt = ROOT / folder / "depth-throughput.txt"
        head = txt.read_text(errors="replace").splitlines()[0] if txt.exists() else ""
        hm = re.match(r"#\s*\S+:?\s+(\S+\.gguf)\s+(.*?)\s+llama\.cpp\s+(\S+)\s+(\S+)", head)
        recall = []  # every needle-deep*.txt / semantic-deep*.txt (one per context size), shallowest first
        for kind in ("needle", "semantic"):
            for p in sorted((ROOT / folder).glob(f"{kind}-deep*.txt")):
                m = re.search(r"recall (\d+)/(\d+) at ~(\d+) tokens", p.read_text(errors="replace"))
                if m:
                    recall.append({"kind": kind, "pass": int(m.group(1)), "total": int(m.group(2)),
                                   "tokens": int(m.group(3)), "path": f"{folder}/{p.name}"})
        recall.sort(key=lambda r: (r["kind"], r["tokens"]))
        measurements["depthsweep"].append({
            "path": f, "txt": f"{folder}/depth-throughput.txt", "model": folder.split("/", 1)[1],
            "gguf": hm.group(1) if hm else None, "flags": hm.group(2) if hm else None,
            "build": hm.group(3) if hm else None, "date": hm.group(4)[:10] if hm else None,
            "pts": pts, "recall": recall})

    # agent-eval (benchmarks/agent-eval/agent_eval.py): one JSON line per run, per label
    measurements["agent"] = []
    for e in tree:
        f = e["p"]
        m = re.match(r"benchmarks/agent-eval/results/([^/]+)/results\.jsonl$", f)
        if not m or m.group(1).startswith("pilot"):
            continue
        runs = [json.loads(l) for l in (ROOT / f).read_text(errors="replace").splitlines() if l.strip()]
        if not runs:
            continue
        summ = ROOT / Path(f).parent / "summary.txt"
        head = {}
        for l in (summ.read_text(errors="replace").splitlines() if summ.exists() else []):
            hm = re.match(r"#\s*(model|host|date|repeats|workers|elapsed)\s*:\s*(.*)", l)
            if hm:
                head[hm.group(1)] = hm.group(2).strip()
        tasks = {}
        for r in runs:
            t = tasks.setdefault(r["task"], {"n": 0, "pass": 0, "fc": 0, "turns": [], "limit": 0})
            t["n"] += 1; t["pass"] += bool(r["pass"]); t["fc"] += bool(r["false_claim"])
            t["turns"].append(r["turns"]); t["limit"] += r["end"] == "turn limit"
        for t in tasks.values():
            t["turns"] = round(mean(t["turns"]), 1)
        tdir = ROOT / "benchmarks/agent-eval/tasks"
        kinds = {}
        for tid in tasks:
            toml = tdir / tid / "task.toml"
            km = re.search(r'^upstream\s*=\s*"https://github.com/([^"]+)"', toml.read_text(), re.M) if toml.exists() else None
            kinds[tid] = km.group(1).split("/")[-1] if km else "synthetic"
        repeats = int(head.get("repeats") or max(r.get("repeat", 1) for r in runs))
        measurements["agent"].append({
            "label": m.group(1), "path": f, "summary": f"benchmarks/agent-eval/results/{m.group(1)}/summary.txt",
            "preset": head.get("model"), "build": (head.get("host") or "").split()[-1] if head.get("host") else None,
            "date": (head.get("date") or "")[:10], "repeats": repeats,
            "runs": len(runs), "pass": sum(bool(r["pass"]) for r in runs),
            "claimed": sum(bool(r["claimed"]) for r in runs), "fc": sum(bool(r["false_claim"]) for r in runs),
            "limit": sum(r["end"] == "turn limit" for r in runs), "bad": sum(r.get("bad_calls", 0) for r in runs),
            "turns": round(mean([r["turns"] for r in runs]), 1), "wall": round(mean([r["wall_s"] for r in runs])),
            "wall_min": round(mean([r["wall_s"] for r in runs]) / 60, 1),
            "tokens": round(mean([r["completion_tokens"] for r in runs])),
            # par_eval.py runs: agents at once and wall-clock minutes; a sequential run's elapsed is its runs' sum
            "workers": int(head.get("workers") or 1),
            "elapsed": float(head["elapsed"].split()[0]) if head.get("elapsed") else round(sum(r["wall_s"] for r in runs) / 60, 1),
            "turns_sum": sum(r["turns"] for r in runs),
            "tasks": tasks, "kinds": kinds, "keys": [[r["task"], r.get("repeat", 1), bool(r["pass"])] for r in runs]})

    # the DeepSeek harness's two ways of calling tools (agnes-31-flash/harness.py): one JSON line per run
    measurements["dsh"] = []
    for name, label in (("Qwen4-35B-A3B", "qwen4"), ("Agnes 3.1 Flash", "agnes")):
        f = f"benchmarks/agnes-31-flash/run/harness-{label}.jsonl"
        if f not in fileset:
            continue
        rows = [json.loads(l) for l in (ROOT / f).read_text().splitlines() if l.strip()]
        for mode, how in (("native", "normal tool calls"), ("ptc", "calls made from code")):
            x = [r for r in rows if r["mode"] == mode]
            measurements["dsh"].append({"name": name, "how": how, "path": f, "runs": len(x), "pass": sum(r["pass"] for r in x), "calls": sum(r["calls"] for r in x),
                                        "failed": sum(n for r in x for k, n in r["call_status"].items() if k != "completed")})

    # engine A/Bs (engine-ab.py): one JSON line per request, medians per arm
    ENGINE_AB_ARMS = {"llama-q6": "llama.cpp Q6, 2 cards", "llama-q6-mtp": "llama.cpp Q6 + MTP, 2 cards",
                      "llama-q4-mtp": "llama.cpp Q4 + MTP, 2 cards", "strata-q4": "Strata Q4 + MTP, R9700",
                      "strata-q6": "Strata Q6, R9700",
                      # engine-ab-inkling (2026-11-23): Inkling-2-Mini, R9700 alone, 128K
                      "llama-q8": "llama.cpp Q8", "llama-q8-branch": "llama.cpp Q8, branch, 7 commits (-ub 512)", "strata-q8-nodraft": "Strata Q8",
                      "strata-q8-dspark": "Strata Q8 + DSpark", "strata-sq20-nodraft": "Strata SQ-20",
                      "strata-sq20-dspark": "Strata SQ-20 + DSpark",
                      # the same two arms re-run 2026-11-28, after the rebase and the Strata update
                      "llama-q8-branch-rebased": "llama.cpp Q8, rebased branch",
                      "strata-q8-nodraft-0.2.22": "Strata Q8, 0.2.22",
                      # 2026-11-28, later: the depth-mix fix on the router build, and plain upstream at -ub 512
                      "llama-q8-router-depthmix": "llama.cpp Q8, depth-mix fix",
                      "llama-q8-upstream-8e2": "llama.cpp Q8, upstream only"}
    measurements["engineab"] = []
    for e in tree:
        f = e["p"]
        if not re.match(r"benchmarks/(raw/)?engine-ab-[^/]+/results\.jsonl$", f):
            continue
        by = {}
        for line in (ROOT / f).read_text(errors="replace").splitlines():
            if line.strip():
                r = json.loads(line)
                by.setdefault(r["label"], []).append(r)
        arms = []
        for label, rows in by.items():
            med = lambda xs: round(median(xs), 1) if xs else None
            gen = {n: med([r["decode_tps"] for r in rows if r["kind"] == "gen" and r["name"] == n and r["decode_tps"]])
                   for n in dict.fromkeys(r["name"] for r in rows if r["kind"] == "gen")}
            depth = {n: {"pp": med([r["prefill_tps"] for r in rows if r["kind"] == "depth" and r["name"] == n]),
                         "tg": med([r["decode_tps"] for r in rows if r["kind"] == "depth" and r["name"] == n]),
                         "ttft": med([r["ttft_s"] for r in rows if r["kind"] == "depth" and r["name"] == n])}
                     for n in dict.fromkeys(r["name"] for r in rows if r["kind"] == "depth")}
            vf = ROOT / Path(f).parent / "logs" / f"vram-{label}.txt"
            arms.append({"label": label, "name": ENGINE_AB_ARMS.get(label, label), "gen": gen, "depth": depth,
                         "n": len(rows), "vram": vf.read_text().strip() if vf.exists() else None,
                         "engine": "strata" if label.startswith("strata") else "llama.cpp"})
        measurements["engineab"].append({"path": f, "dir": str(Path(f).parent), "arms": arms})

    # other engines against llama.cpp (benchmarks/radiance-q6/engine-bench.py): one JSON per arm in run-*/,
    # llama.cpp's single-stream tests in branch-np1.json and its streams test in branch-np4.json
    # (run folder, model page it belongs on, write-up, card title, card note, [(json files, arm label, engine)])
    # (benchmarks/radiance-213: its arm names, the page without "-2.13", write-up, title, how the test kept thinking out)
    RAD213 = [("ink", "w7", "inkling-2-mini-radiance-i8-u6e", "radiance-inkling.md", "Inkling 2 Mini", "least thinking"),
              ("hink", "w7", "huihui-inkling-2-mini-abliterated-radiance-i8-u6e", "huihui-radiance.md", "Huihui Inkling 2 Mini abliterated", "least thinking"),
              ("gem", "t30", "gemma-4-12B-it-radiance-i8g", "radiance-gemma4-12b.md", "Gemma 4 12B", "thinking off")]
    OTHER_ENGINE_RUNS = [
        ("benchmarks/qwen4-speed/run-bench", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-qwen4.md",
         "Radiance IQ6R: the setup of 2026-12-12 against the quicker one of 2026-12-24",
         "The same model file, both cards, 256K window, greedy, thinking off, timed from the client, one run each, so 5-10% is noise. This test does not show "
         "what changed most: the wait before a follow-up turn and the server's start (see the write-up). The new setup is Radiance 2.13.0 with two small changes and up to 15 drafts a step.",
         [(("bench-now.json",), "setup of 2026-12-12 (Radiance 2.9.0)", "radiance"),
          (("bench-dg15.json",), "on the router since 2026-12-24 (Radiance 2.13.0, changed)", "radiance")]),
        ("benchmarks/qwen4-iq8r-speed", QWEN4_8BIT, "radiance-qwen4.md",
         "Radiance IQ8R: the setup of 2026-12-11 against the quicker one of 2026-12-31",
         "The same 8-bit weights, both cards, 256K window, greedy, thinking off, timed from the client, one run each, so 5-10% is noise. The quicker one drafts with Qwen4's own MTP block, "
         "up to 15 drafts a step, on Radiance 2.13.0 with two small changes. This test does not show the wait before a follow-up turn (see the write-up).",
         [(("run-speed/preset-20261231/bench-preset-20261231.json",), "IQ8R + DFlash2, Radiance 2.9.0", "radiance"),
          (("run-speed/preset-new/bench-preset-new.json",), "on the router since 2026-12-31: IQ8R + own drafter, Radiance 2.13.0 (changed)", "radiance")]),
        ("benchmarks/huihui-qwen4-speed", HUIHUI_Q4, "huihui-qwen4-inkling.md",
         "Huihui Qwen4 abliterated on Radiance: the 8-bit setup of 2026-12-12 against the quicker 6-bit one of 2026-12-24",
         "Both cards, 256K window, greedy, thinking off, timed from the client, one run each, so 5-10% is noise. The quicker one is the regular Qwen4's 6-bit file with "
         "the matrices the ablation changed put in at 8 bits, drafting with Qwen4's own MTP block. This test does not show the wait before a follow-up turn (see the write-up).",
         [(("run-now/preset-20261224/bench-preset-20261224.json",), "IQ8R + DFlash2, Radiance 2.9.0", "radiance"),
          (("run-served/iq6/bench-iq6.json",), "on the router since 2026-12-25: IQ6R + own drafter, Radiance 2.13.0 (changed)", "radiance")]),
        *(("benchmarks/radiance-213", f"{page}-2.13", doc, f"{name} on Radiance: the setup of 2026-12-12 against the quicker one of 2026-12-25",
           f"The same model file, both cards, 256K window, greedy, {quiet}, timed from the client, one run each, so 5-10% is noise. The quicker one is Radiance 2.13.0 with drafts that "
           "are drawn together with the model's own words (a change made here). This test does not show the wait before a follow-up turn (see the write-up).",
           [((f"run-now/{m}-now/bench-{m}-now.json",), "setup of 2026-12-12 (Radiance 2.9.0)", "radiance"),
            ((f"run-best/{m}-{best}/bench-{m}-{best}.json",), f"on the router {'from 2026-12-25 to 31' if m == 'gem' else 'since 2026-12-25'} (Radiance 2.13.0, changed)", "radiance")])
          for m, best, page, doc, name, quiet in RAD213),
        ("benchmarks/radiance-213/run-price", "gemma-4-12B-it-radiance-i8g-2.13", "radiance-gemma4-12b.md", "Gemma 4 12B on Radiance: writing speed by length of the conversation (2026-12-25)",
         "Six sampled replies of up to 500 tokens at each length, all about the same wiki text, thinking off, both cards. Good to about \u00b15%, the shortest to about \u00b112%: "
         "on prose the quicker setup's gain is gone from ~120K tokens on.",
         [(("lengths-gem-now.json",), "setup of 2026-12-12 (Radiance 2.9.0)", "radiance"), (("lengths-gem-t30.json",), "on the router from 2026-12-25 to 31 (Radiance 2.13.0, changed)", "radiance")]),
        ("benchmarks/radiance-213/run-price", "inkling-2-mini-radiance-i8-u6e-2.13", "radiance-inkling.md", "Inkling 2 Mini on Radiance: writing speed near the end of the 256K window (2026-12-25)",
         "Six sampled replies of up to 500 tokens about the same ~250K tokens of wiki text, least thinking, both cards. The replies differ a lot from each other: the gain is +11% "
         "with a 95% interval of -8 to +36%.",
         [(("lengths-ink-now.json",), "setup of 2026-12-12 (Radiance 2.9.0)", "radiance"), (("lengths-ink-w7.json",), "on the router since 2026-12-25 (Radiance 2.13.0, changed)", "radiance")]),
        ("benchmarks/radiance-q6/run-20261210-1637", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-qwen4.md",
         "Other engines on the same card",
         "All on the R9700 alone at 80K context, n-gram table pinned in RAM, timed from the client, greedy, "
         "thinking off. Each depth point is one 150-256 token reply (about ±10%).",
         [(("branch-np1.json", "branch-np4.json"), "llama.cpp fork, UD-Q6_K_XL, MTP 2", "llama.cpp"),
          (("radiance2.json",), "Radiance 2.8, IQ6R, MTP 2", "radiance"),
          (("radiance6.json",), "Radiance 2.8, IQ6R, MTP up to 6", "radiance")]),
        ("benchmarks/radiance-tp2", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-qwen4.md",
         "Radiance on one card against both cards",
         "The router's config: 128K context, bf16 KV, n-gram table read from the SATA SSD, MTP up to 6, greedy, "
         "thinking off. Both cards = tensor parallel over the RX 9070 XT and the R9700, with a pinned host pool "
         "for the experts the 16 GB card cannot hold. Prefill depends on how warm the table's row cache is: the "
         "first prompt after a load reads more rows from disk.",
         [(("run-20261210-1810/tp1.json",), "R9700 alone (2.0 GiB locked RAM)", "radiance"),
          (("run-20261210-1816-pool2/tp2-pool6.5g.json",), "both cards, 128K (9.4 GiB locked)", "radiance"),
          (("run-20261210-1816-pool2/tp2-64k-pool5g.json",), "both cards, 64K (7.8 GiB locked)", "radiance")]),
        ("benchmarks/radiance-tp2", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-qwen4.md",
         "Radiance near full 128K context",
         "The same two configs with ~60K and ~118K wikitext prompts (prefill: one output token; decode: one reply of "
         "up to 256 tokens after a prompt of that length). One reply per point, so decode moves with how well MTP "
         "drafts that text; prefill moves with how warm the table's row cache is.",
         [(("run-20261210-1825-long/tp1.json",), "R9700 alone, table on SATA", "radiance"),
          (("run-20261210-1825-long/tp2-pool6.5g.json",), "both cards, table on SATA", "radiance"),
          (("run-20261210-1903-nvme/long/tp1-nvme.json",), "R9700 alone, table on NVMe", "radiance"),
          (("run-20261210-1903-nvme/long/tp2-nvme.json",), "both cards, table on NVMe", "radiance")]),
        ("benchmarks/radiance-tp2", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-qwen4.md",
         "Radiance: n-gram table on the SATA SSD against the NVMe",
         "The router's config (128K, MTP up to 6, greedy, thinking off) with the 19 GiB PLE n-gram table read from "
         "the .rad on the SATA SSD or from its own copy on the NVMe (ngram-placement: disk=DIR). Same RAM; the "
         "NVMe serves ~16x more random reads. Both cards = tensor parallel with a 6.5 GiB pinned host pool.",
         [(("run-20261210-1810/tp1.json",), "R9700 alone, SATA", "radiance"),
          (("run-20261210-1903-nvme/tp1-nvme.json",), "R9700 alone, NVMe", "radiance"),
          (("run-20261210-1816-pool2/tp2-pool6.5g.json",), "both cards, SATA", "radiance"),
          (("run-20261210-1903-nvme/tp2-nvme.json",), "both cards, NVMe (router)", "radiance")]),
        ("benchmarks", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-qwen4.md",
         "Radiance on both cards: IQ8R against IQ6R",
         "The router's config on both cards (tensor parallel, 128K, bf16 KV, n-gram table on the NVMe), greedy, thinking "
         "off. IQ8R: StillDeadcode's all-int8 build with DFlash2 up to 7, 11 GiB pinned host pool (13.9 GiB locked). "
         "IQ6R: MTP up to 6, 6.5 GiB pool (9.4 GiB locked). Against BF16 both sit at the reference's floor (KLD 0.0265 "
         "vs 0.0280).",
         [(("radiance-tp2/run-20261210-1903-nvme/tp2-nvme.json",), "IQ6R, both cards (router)", "radiance"),
          (("radiance-iq8r/run-20261211-0516-nvme/tp2-nvme-warm.json",), "IQ8R, both cards", "radiance")]),
        ("benchmarks/radiance-profile/run-20261212-0904", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-qwen4-profile.md",
         "Radiance IQ6R: BF16 against E4M3 hyper-connection weights",
         "Radiance 2.9.0, greedy, thinking off, 4 prompts x 512 tokens. RADIANCE_HC_QUANT_E4M3=1 quantises the "
         "hyper-connection mixing weights (BF16 in the IQ6R, ~640 MiB a decode step) to E4M3 at load. KLD against BF16 "
         "0.0280 default, 0.0283 E4M3 (inside the error).",
         [(("tp1-nd.json",), "R9700, no drafter, BF16 mix", "radiance"),
          (("tp1-nd-e4m3.json",), "R9700, no drafter, E4M3 mix", "radiance"),
          (("tp2-router.json",), "both cards, MTP (router), BF16 mix", "radiance"),
          (("tp2-router-e4m3.json",), "both cards, MTP (router), E4M3 mix", "radiance")]),
        ("benchmarks/radiance-long", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-qwen4-long.md",
         "Radiance IQ6R with a 512K window: i8 against bf16 KV",
         "Both cards, the router's IQ6R config with a 512K window (Radiance 2.9.0). Each point is one wikitext prompt "
         "with five facts planted at 5-95% depth: prefill = time to the first token, decode = a 400-token summary of "
         "the same prompt. Needle recall was 5/5 at every point. i8 is the router preset "
         "qwen4-35B-A3B-radiance-iq6r-512k (11.5 GiB locked RAM); bf16 needs 17.0 GiB and leaves the experts less VRAM.",
         [(("run-20261212-needle/512k-i8.json",), "512K window, i8 KV (router preset)", "radiance"),
          (("run-20261212-needle/512k-bf16.json",), "512K window, bf16 KV", "radiance")]),
        ("benchmarks/radiance-long", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-qwen4-long.md",
         "Radiance IQ6R with a 1M window",
         "The same config with a 1M window and i8 KV (20.2 GiB locked RAM; with 30 GiB of RAM ~5.5 GiB was left, so it "
         "became a router preset, qwen4-35B-A3B-radiance-iq6r-1m, only on 2026-12-18 with 128 GB). "
         "Needle recall 5/5 at every point, up to 1,000,377 tokens. Past 256K it is slower than the 512K preset at the "
         "same depth (decode 136 against 271 tok/s at ~500K): the larger cache leaves the experts 3.5 GiB of VRAM a "
         "card instead of 7.8, so more of them stream from host RAM.",
         [(("run-20261212-needle/1m-i8.json",), "1M window, i8 KV", "radiance")]),
        ("benchmarks/radiance-long", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-128gb-ram.md",
         "Radiance IQ6R, 128K: KV cache in VRAM against KV streaming (2026-12-18)",
         "The router's 128K IQ6R config against the same with kv-resident 32768 (raised to 57,456 by Radiance): the KV "
         "cache lives in pinned RAM (5.5 GiB) with a ring in VRAM, so the experts get 10.8 GiB of VRAM a card instead of "
         "8.6 and the host pool drops to 2 GiB. Needle prompts as above, recall 5/5 everywhere. Prefill is unchanged, "
         "decode loses at depth: streaming is not used.",
         [(("run-20261218-128k/128k-base.json",), "KV in VRAM (router preset)", "radiance"),
          (("run-20261218-128k/128k-s32-p2k.json",), "KV streamed from RAM", "radiance")]),
        ("benchmarks/radiance-long", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-128gb-ram.md",
         "Radiance IQ6R, 1M: the new router preset against KV streaming (2026-12-18)",
         "With 128 GB of RAM the 1M config became a router preset (qwen4-35B-A3B-radiance-iq6r-1m: i8 KV, 17 GiB host "
         "pool, 20 GiB locked plus the 16 GiB prefix tier). Streaming the KV cache from RAM still needs 5 GiB of VRAM "
         "for one 1M sequence (indexer and stage), so it saves the experts little, locks 62 GiB, and prefills 258K "
         "40% slower. Recall 5/5 at every point.",
         [(("run-20261218-1m/1m-i8.json",), "1M, KV in VRAM (router preset)", "radiance"),
          (("run-20261218-1m/1m-i8-s32.json",), "1M, KV streamed from RAM", "radiance")]),
        ("benchmarks/radiance-long", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-128gb-ram.md",
         "Huihui Qwen4 abliterated IQ8R with a 512K window (2026-12-18)",
         "Router preset huihui-qwen4-35B-A3B-abliterated-radiance-iq8r-512k: the huihui 128K IQ8R config with i8 KV and a "
         "16 GiB host pool (~19 GiB locked plus the 16 GiB prefix tier), measured through the router with the needle "
         "prompts above. Recall 5/5 at every point.",
         [(("run-20261218-huihui-512k/huihui-qwen4-35B-A3B-abliterated-radiance-iq8r-512k.json",), "huihui IQ8R, 512K, i8 KV", "radiance")]),
        ("benchmarks/radiance-long", "huihui-inkling-2-mini-abliterated-radiance-i8-u6e", "radiance-128gb-ram.md",
         "Huihui Inkling with a 512K window (2026-12-18)",
         "Router preset huihui-inkling-2-mini-abliterated-radiance-u6e-512k: bf16 KV and an 11 GiB host pool, both cards, "
         "measured through the router (wikitext needle prompt: prefill = time to first token, decode = a 400-token summary). "
         "Recall 5/5 at both sizes. With i8 KV (2 GiB pool) it decoded 59 tok/s at 505K but recalled only 2 of 5 facts, "
         "so the preset keeps bf16.",
         [(("run-20261218-huihui-512k/huihui-inkling-2-mini-abliterated-radiance-u6e-512k.json",), "huihui Inkling, 512K, bf16 KV", "radiance")]),
        ("benchmarks/radiance-256k", "qwen4-35B-A3B-UD-Q6_K_XL", "radiance-256k.md",
         "Qwen4 router presets at 256K (2026-12-19)",
         "One 256K preset per model since 2026-12-19 (bf16 KV, host pools raised: IQ6R 9.5 GiB, IQ8R 16 GiB), measured "
         "through the router with the needle prompt above at ~246K tokens: prefill = time to the first token, decode = a "
         "400-token summary. Recall 5/5 on all three.",
         [(("run-20261219-1817/qwen4-35B-A3B-radiance-iq6r-256k.json",), "IQ6R, 256K (default)", "radiance"),
          (("run-20261219-1817/qwen4-35B-A3B-radiance-iq8r-256k.json",), "IQ8R, 256K", "radiance"),
          (("run-20261219-1817/huihui-qwen4-35B-A3B-abliterated-radiance-iq8r-256k.json",), "huihui IQ8R, 256K", "radiance")]),
        *(("benchmarks/qwen4-512k/run-checks", page, "radiance-256k.md", f"{name} with a 512K window (2026-12-31)",
           "On the router since 2026-12-31 with an 8-bit KV cache in the place of BF16, both cards. One text prompt of ~246K and one of ~493K tokens, each with five facts planted at 5-95% depth: "
           "prefill = time to the first token, decode = a 400-token summary. All five facts found at both lengths; one run each.",
           [((f"{arm}/needle-{arm}.json",), "512K window, 8-bit KV", "radiance")])
          for page, name, arm in ((QWEN4_NOW, "Qwen4-35B-A3B IQ6R", "iq6r-512k"), (QWEN4_8BIT, "Qwen4-35B-A3B IQ8R", "iq8r-512k"), (HUIHUI_Q4, "Huihui Qwen4 abliterated IQ6R", "huihui-512k"))),
        ("benchmarks/qwen4-1m/run-checks", QWEN4_NOW, "radiance-256k.md", "Qwen4-35B-A3B IQ6R with a 1M window, a test (2027-01-01)",
         "The router's setup with a 1M window and a larger host pool (17 GiB, 44 GiB of RAM locked in all); the router itself stays at 512K. One text prompt at each length with five facts planted at 5-95% depth: "
         "prefill = time to the first token, decode = a 400-token summary. All five facts found at every length, up to 1,000,377 tokens; one run each. Against the 512K window above: 90 s instead of 55 to read ~493K tokens, "
         "225 tok/s instead of 255 there, and 1% slower on everyday coding turns.",
         [(("iq6r-1m/needle-iq6r-1m.json",), "1M window, 8-bit KV", "radiance")]),
        ("benchmarks/qwen38-27b-radiance", "qwen3.8-27B-Q8_0", "radiance-qwen38-27b.md",
         "Radiance (IQ8R) against llama.cpp (Q8_0)",
         "128K context, greedy, thinking off, timed from the client. Radiance 2.8 serving StillDeadcode's published IQ8R "
         "(int8 W8A8, DFlash2 drafter); llama.cpp the router preset it replaced (Q8_0 + MTP head, q8_0 KV, both cards). "
         "Against BF16: Q8_0 KLD 0.00023, Radiance 0.00026-0.00030. Both cards: the 16 GB card limits the KV cache to "
         "~11K tokens (bf16) or ~25K (int8), so those runs stop before the 30K point.",
         [(("run-speed/llama-np1.json", "run-speed/llama-np4.json"), "llama.cpp, Q8_0, MTP, both cards", "llama.cpp"),
          (("run-speed/rad-tp1.json",), "Radiance 2.8, IQ8R, R9700, int8 KV (router)", "radiance"),
          (("run-speed/rad-tp2.json",), "Radiance 2.8, IQ8R, both cards, bf16 KV", "radiance"),
          (("run-speed-hp/rad-tp2-hp.json",), "Radiance 2.8, IQ8R, both cards, int8 KV", "radiance")]),
        ("benchmarks/glimmer-uncensored-radiance", "glimmer-1.5", "glimmer-uncensored-radiance.md",
         "Muse Glimmer 1.5 Uncensored: Radiance against llama.cpp (2026-12-20)",
         "AtomicChat's abliterated GGUF; the Radiance builds were converted here from its Q8_0 (Radiance 2.9.0, Meta's "
         "DFlash2 drafter). 128K context, greedy, reasoning effort low, timed from the client. Quality against the Q8_0 "
         "(chat KLD, top-20): Q4_K_M 0.036 (93.8% same top token), Radiance IQ4R-V4 0.025 (94.5%; GPTQ, MLP calibrated "
         "here; on one card: on both cards Radiance up to 2.13.0 misreads 1% of the MLP and drifts 0.067, fixed here on 2026-12-24), Radiance W4A8 0.111 (88.9%; data-free int4 rounding), Radiance IQ8R 0.0013 (98.9%; does not fit the "
         "cards with its drafter, so it is not charted). The two-card IQ4R-V4 runs keep the vision tower in host RAM.",
         [(("run-w4a8/llama-q8-df-np1.json", "run-w4a8/llama-q8-df-np4.json"), "llama.cpp, Q8_0, DFlash-2, both cards", "llama.cpp"),
          (("run-q4/llama-q4-df-np1.json", "run-q4/llama-q4-df-np4.json"), "llama.cpp, Q4_K_M, DFlash-2, R9700", "llama.cpp"),
          (("run-w4a8b/rad-w4a8-tp1-nd.json",), "Radiance, W4A8, R9700, no drafter", "radiance"),
          (("run-w4a8b/rad-w4a8-tp1.json",), "Radiance, W4A8, R9700, DFlash2", "radiance"),
          (("run-w4a8h8/rad-w4a8h8-tp1.json",), "Radiance, W4A8 + int8 head, R9700, DFlash2", "radiance"),
          (("run-w4a8h8/rad-w4a8h8-tp1-ad.json",), "Radiance, W4A8 + int8 head, adaptive window", "radiance"),
          (("run-q4/rad-w4a8h8-tp1-kv8-ad.json",), "Radiance, W4A8 + int8 head, adaptive, int8 KV", "radiance"),
          (("run-iq4r/rad-iq4r-v4-tp1-ad.json",), "Radiance, IQ4R-V4, R9700, adaptive", "radiance"),
          (("run-iq4r/rad-iq4r-v4h8-tp1-ad.json",), "Radiance, IQ4R-V4 + int8 head, R9700, adaptive", "radiance"),
          (("run-iq4r/rad-iq4r-v4-tp2-vr-ad.json",), "Radiance, IQ4R-V4, both cards, adaptive", "radiance"),
          (("run-iq4r/rad-iq4r-v4h8-tp2-vr-ad.json",), "Radiance, IQ4R-V4 + int8 head, both cards, adaptive", "radiance")]),
        ("benchmarks/huihui-glimmer/run-both", HUIHUI_GL, "huihui-glimmer.md",
         "Muse Glimmer 1.5 abliterated by huihui-ai: Radiance, llama.cpp, and the uncensored Glimmer it replaced on the router (2026-12-30)",
         "Both cards, 256K window, greedy, reasoning effort low, timed from the client, one run each. The first two are the same model at different bits on different engines; "
         "the third is another uncensored version, AtomicChat's, in the same format and setup as the first.",
         [(("../radiance/router-20261230/engine-bench.json",), "huihui, IQ4R-V4, Radiance (on the router since 2026-12-30)", "radiance"),
          (("speed.json",), "huihui, UD-Q6_K_XL, llama.cpp, DFlash", "llama.cpp"),
          (("../../glimmer-uncensored-radiance/speed-20261224/final/bench-cand.json",), "AtomicChat, IQ4R-V4, Radiance (on the router until then)", "radiance")]),
        ("benchmarks/glimmer-uncensored-radiance/speed-20261224/final", "glimmer-1.5", "glimmer-uncensored-radiance.md",
         "Muse Glimmer 1.5 Uncensored on Radiance: the setup of 2026-12-20 against the faster one, on the router from 2026-12-24 to 30",
         "The same model file, both cards, 256K window, greedy, reasoning effort low, timed from the client, one run each. The new setup is Radiance "
         "2.13.0 with a fix for how it cuts this model's MLP between two cards (KLD against the Q8_0 0.067 -> 0.025), coupled drafts, and the drafter's copy "
         "of the output layer at 2 bits instead of 16.",
         [(("bench-now.json",), "setup of 2026-12-20 (Radiance 2.9.0)", "radiance"),
          (("bench-cand.json",), "new setup (Radiance 2.13.0, fixed)", "radiance")]),
        ("benchmarks/deepseek-v41-1214", "deepseek-v41-1214", "deepseek-v41-1214.md",
         "DeepSeek V4.1 Flash 1214 (1.83 bpw): splitting the experts between the cards",
         "Radiance fork bf947001, both cards, ~98 GiB of experts in RAM, fp8 KV, DSpark drafter, thinking off. The split is "
         "experts on the RX 9070 XT / R9700. One run each, so 1-3 tok/s is noise. DDR5-5600 unless the label says 4800; the "
         "5600 setting later proved unstable.",
         [(("run-split/s96.json",), "96 / 288", "radiance"),
          (("run-split/s128.json",), "128 / 256", "radiance"),
          (("run-split/s160.json",), "160 / 224", "radiance"),
          (("run-split/s160-p100.json",), "160 / 224, 98 GiB pool", "radiance"),
          (("run-split/s176.json",), "176 / 208", "radiance"),
          (("run-split/s192.json",), "192 / 192", "radiance"),
          (("run-basics/s144-256k.json",), "144 / 240, 256K window", "radiance"),
          (("run-resume-4800/s144-256k-4800.json",), "144 / 240, 256K window, DDR5-4800", "radiance")]),
        ("benchmarks/deepseek-v41-1214", "deepseek-v41-1214", "deepseek-v41-1214.md",
         "DeepSeek V4.1 Flash 1214 (1.83 bpw): long prompts",
         "The 144 / 240 split with a 256K window. Each point is one wikitext prompt with five facts planted at 5-95% depth; "
         "recall was 5/5 at every point.",
         [(("run-basics/s144-256k-needle.json",), "144 / 240, 256K window", "radiance")]),
        ("benchmarks/mistral5-nano/radiance/run-20261223-speed", "mistral5-nano", "mistral5-nano-radiance.md",
         "Mistral 5 Nano on Radiance: the setup of 2026-12-19 against the faster one, on the router since 2026-12-24",
         "Stock Radiance 2.13.0 with coupled drafting against the fork build served from 2026-12-19 to 24: on the same file, on Mistral's release "
         "converted again with no layer left at 16-bit (the new setup), and on danielcherubini's 3-bit build, whose answers sit 4 times further from "
         "the reference. Both cards, 256K window, greedy, prompts of 2K to 180K tokens; one run each.",
         [(("bench-now.json",), "old setup, 8-bit", "radiance"),
          (("bench-fast.json",), "new settings, same file", "radiance"),
          (("bench-v2-q2.json",), "new setup: file converted again", "radiance"),
          (("bench-fast3bit.json",), "new settings, 3-bit build", "radiance")]),
        ("benchmarks/agnes-31-flash/run", "agnes-3.1-flash-radiance-IQ6R", "agnes-31-flash.md",
         "Agnes 3.1 Flash against the Qwen4 it is made from (2027-01-02)",
         "The same engine, recipe and 256K window for both: Radiance 2.13.0, 6-bit experts, both cards, greedy, thinking off, timed from the client. Flash has 48 layers to Qwen4's 40, so it is slower. "
         "Each depth point is one reply. Tested only, not on the router.",
         [(("bench-agnes-flash.json",), "Agnes 3.1 Flash IQ6R", "radiance"),
          (("../../qwen4-512k/run-speed/iq6r-256k/bench-iq6r-256k.json",), "Qwen4-35B-A3B IQ6R", "radiance")]),
        ("benchmarks/cascade3-radiance", "cascade-3", "cascade3-radiance.md",
         "Nemotron Cascade 3 on Radiance (a plugin port) against llama.cpp (2026-12-20)",
         "No Radiance release serves Cascade 3 (a plain MoE, 1,856-wide experts); the nemotronh plugin was extended on a "
         "fork branch and built against the 2.11.0 image. Builds converted here from the BF16 release. 128K context, "
         "greedy, thinking off, timed from the client. Quality against the llama.cpp Q8_0 (chat KLD, top-20): Radiance "
         "IQ6R 0.029 (95.9%; 6-bit experts, calibrated), "
         "IQ4R-V4 0.045 (94.6% same top token; GPTQ, experts calibrated here), llama.cpp Q4_K_M 0.095 (91.7%; no "
         "imatrix), Radiance W4I8 0.079 (92.9%; data-free int4 rounding), Radiance IQ8R 0.022 (96.3%; does not fit the "
         "two cards, served with experts in host RAM only for this check).",
         [(("run-speed/llama-q8-np1.json", "run-speed/llama-q8-np4.json"), "llama.cpp, Q8_0, both cards (router)", "llama.cpp"),
          (("run-speed/llama-q4-np1.json", "run-speed/llama-q4-np4.json"), "llama.cpp, Q4_K_M, both cards", "llama.cpp"),
          (("run-speed/llama-q4-r9700-np1.json", "run-speed/llama-q4-r9700-np4.json"), "llama.cpp, Q4_K_M, R9700", "llama.cpp"),
          (("run-speed/rad-iq4r-v4-tp1.json",), "Radiance, IQ4R-V4, R9700", "radiance"),
          (("run-speed/rad-iq4r-v4-tp2.json",), "Radiance, IQ4R-V4, both cards", "radiance"),
          (("run-speed-iq6r/rad-iq6r-tp1.json",), "Radiance, IQ6R, R9700", "radiance"),
          (("run-speed-iq6r/rad-iq6r-tp2.json",), "Radiance, IQ6R, both cards", "radiance"),
          (("run-speed/rad-w4i8-tp2.json",), "Radiance, W4I8, both cards", "radiance")]),
        ("benchmarks/gemma4-12b-radiance/run-speed", "gemma-4-12B-it-BF16", "radiance-gemma4-12b.md",
         "Radiance (int8 and BF16 .rad) against llama.cpp (BF16)",
         "R9700 alone, 256K, greedy, thinking off, timed from the client. Radiance 2.8 serving .rad files converted here "
         "from Google's release with the assistant drafter; llama.cpp the router preset (ggml-org BF16 + MTP head). "
         "Against llama.cpp BF16: Radiance int8 KLD 0.0053 (98.4% same top token), Radiance BF16 0.0007. "
         "Both cards (2026-12-12, Radiance 2.9, the router's setting since): 1.7x the decode at the same 256K.",
         [(("llama-np1.json", "llama-np4.json"), "llama.cpp, BF16, MTP", "llama.cpp"),
          (("rad-bf16.json",), "Radiance 2.8, BF16, drafter", "radiance"),
          (("rad-i8g.json",), "Radiance 2.8, int8, drafter", "radiance"),
          (("rad-i8g-nd.json",), "Radiance 2.8, int8, no drafter", "radiance"),
          (("../run-speed-tp2/rad-i8g-tp2.json",), "Radiance 2.9, int8, drafter, both cards", "radiance")]),
        ("benchmarks/inkling-radiance/run-20261210-2153", "inkling-2-mini-UD-Q8_K_XL", "radiance-inkling.md",
         "Radiance (IQ4R-V4) against llama.cpp (UD-Q8_K_XL)",
         "128K context, greedy, reasoning_effort 0, timed from the client. Not the same weights: Radiance serves "
         "StillDeadcode's ~4-bit IQ4R-V4 (KLD 0.0072 against BF16, 97.5% same top token), llama.cpp the ~8-bit "
         "UD-Q8_K_XL (0.0014, 98.9%). The int8 Radiance build (int8 attention, NVFP4 experts, DSpark drafter) does not "
         "load in any release; built from Codeberg PR #586, the tree its card names, it scores KLD 0.0020 (98.6%). "
         "Converted here for 2.9 with 6-bit experts and DFlash2: KLD 0.0027 (98.6%). "
         "Drafters: DFlash2 (IQ4R) and DSpark (int8), up to 7 tokens on an adaptive window; llama.cpp has no Inkling drafter.",
         [(("llama-np1.json", "llama-np4.json"), "llama.cpp router build, UD-Q8_K_XL, R9700", "llama.cpp"),
          (("iq4-tp1-nd.json",), "Radiance 2.8, IQ4R-V4, R9700, no drafter", "radiance"),
          (("iq4-tp1.json",), "Radiance 2.8, IQ4R-V4, R9700, DFlash2", "radiance"),
          (("iq4-tp2.json",), "Radiance 2.8, IQ4R-V4, both cards, DFlash2", "radiance"),
          (("../run-20261212-0624-ds/ds-tp1-nd.json",), "Radiance PR #586, int8, R9700, no drafter", "radiance"),
          (("../run-20261212-0624-ds/ds-tp1.json",), "Radiance PR #586, int8, R9700, DSpark", "radiance"),
          (("../run-20261212-0624-ds/ds-tp2.json",), "Radiance PR #586, int8, both cards, DSpark", "radiance"),
          (("../run-20261212-u6/u6-tp1-nd.json",), "Radiance 2.9, int8 + 6-bit experts, R9700, no drafter", "radiance"),
          (("../run-20261212-u6/u6-tp1.json",), "Radiance 2.9, int8 + 6-bit experts, R9700, DFlash2", "radiance"),
          (("../run-20261212-u6/u6-tp2.json",), "Radiance 2.9, int8 + 6-bit experts, both cards, DFlash2", "radiance")])]
    measurements["engines"] = []
    for run, model, doc, title, note, arm_defs in OTHER_ENGINE_RUNS:
        arms = []
        for names, label, engine in arm_defs:
            paths = [posixpath.normpath(f"{run}/{n}") for n in names]
            if not all(p in fileset for p in paths):
                break
            js = [json.loads((ROOT / p).read_text()) for p in paths]
            one, conc = js[0], js[-1]
            arms.append({"label": label, "engine": engine, "path": paths[0],
                         "decode": round(one["decode"]["tps"], 1) if "decode" in one else None,
                         "depth": [{"tokens": r["prompt_tokens"], "tps": round(r["decode_tps"], 1)} for r in one.get("depth", [])],
                         "prefill": [{"tokens": r["prompt_tokens"], "tps": round(r["prefill_tps"])} for r in one.get("prefill", [])],
                         "conc": [{"streams": c["streams"], "tps": round(c["aggregate_tps"], 1)} for c in conc.get("conc", [])]})
        else:
            measurements["engines"].append({"run": run, "model": model, "also": ALSO_ON.get(run), "doc": doc_slug(doc), "title": title,
                                            "note": note, "arms": arms})

    # Saved coding conversations sent again (benchmarks/mistral5-nano/radiance/replay-bench.py): one JSON per setup and saved run (NAME,
    # NAME-2, NAME-3; or a path with {} where the pass number goes), pooled over the passes there are; steps = tokens not accepted from a draft.
    # Rows: file name, label, 1 = the new setup
    measurements["replay"] = []
    for model, doc, rp, title, note, rp_rows in [
        ("qwen4-35B-A3B-UD-Q6_K_XL", "radiance-qwen4.md", "benchmarks/qwen4-speed/run-long",
         "Qwen4-35B-A3B IQ6R on Radiance: writing speed and waits on real coding turns, change by change (2026-12-24)",
         "Saved agent-eval conversations (Mistral 5 Nano's, on the 8 hardest tasks) sent again: six turns each, up to 800 tokens a reply, thinking at "
         "effort high. Each bar adds to the one above and is 144 replies in three passes, good to about \u00b14% for the writing speed; the waits are steady.",
         [("now", "setup of 2026-12-12", 0), ("nohyb", "stock Radiance 2.13.0", 0), ("lg", "+ matrix kernel launched early", 0),
          ("lg7", "+ 7 drafts, resume at snapshot", 0), ("dg15", "+ up to 15 drafts: on the router", 1)]),
        (QWEN4_8BIT, "radiance-qwen4.md", "benchmarks/qwen4-iq8r-speed/run-speed",
         "Qwen4-35B-A3B IQ8R on Radiance: writing speed and waits on real coding turns, old setup against new (2026-12-31)",
         "Saved agent-eval conversations (Mistral 5 Nano's, on the 8 hardest tasks) sent again: six turns each, up to 800 tokens a reply, thinking at "
         "effort high; 144 replies in three passes each, good to about \u00b14% for the writing speed; the waits are steady.",
         [("preset-20261231/replay-preset-20261231-nemo-{}", "setup of 2026-12-11: DFlash2, Radiance 2.9.0", 0),
          ("preset-new/replay-preset-new-nemo-{}", "own drafter, Radiance 2.13.0: on router", 1)]),
        (HUIHUI_Q4, "huihui-qwen4-inkling.md", "benchmarks/huihui-qwen4-speed",
         "Huihui Qwen4-35B-A3B abliterated on Radiance: writing speed and waits on real coding turns, change by change (2026-12-24)",
         "Saved agent-eval conversations (Mistral 5 Nano's, on the 8 hardest tasks) sent again: six turns each, up to 800 tokens a reply, thinking at "
         "effort high. Each bar adds to the one above and is 144 replies in three passes, good to about \u00b14% for the writing speed; the waits are steady.",
         [("run-now/preset-20261224/replay-preset-20261224-nemo-{}", "IQ8R + DFlash2: setup of 2026-12-12", 0),
          ("run-steps/df/replay-df-nemo-{}", "+ Radiance 2.13.0, changed as for Qwen4", 0),
          ("run-steps/mtp/replay-mtp-nemo-{}", "+ its own drafter, up to 15 drafts", 0),
          ("run-served/iq6/replay-iq6-nemo-{}", "+ 6 bits where unchanged: on router", 1)]),
        ("inkling-2-mini-radiance-i8-u6e-2.13", "radiance-inkling.md", "benchmarks/radiance-213",
         "Inkling 2 Mini on Radiance: writing speed and waits on real coding turns, change by change (2026-12-25)",
         "Saved agent-eval conversations (Mistral 5 Nano's, on the 8 hardest tasks) sent again: six turns each, up to 800 tokens a reply, thinking at "
         "effort high. Each bar adds to the one above: 144 replies in three passes for the first and the last, 96 in two for the others, good to about \u00b14% for the writing speed; the waits are steady.",
         [("run-now/ink-now/replay-ink-now-nemo-{}", "setup of 2026-12-12 (Radiance 2.9.0)", 0), ("run-look/ink-ker/replay-ink-ker-nemo-{}", "stock Radiance 2.13.0", 0),
          ("run-look/ink-cpl/replay-ink-cpl-nemo-{}", "+ coupled drafts", 0), ("run-look/ink-s20/replay-ink-s20-nemo-{}", "+ checked while it is sure", 0),
          ("run-look/ink-b7/replay-ink-b7-nemo-{}", "+ copied text", 0), ("run-best/ink-w7/replay-ink-w7-nemo-{}", "+ drafter's window kept: on the router", 1)]),
        ("huihui-inkling-2-mini-abliterated-radiance-i8-u6e-2.13", "huihui-radiance.md", "benchmarks/radiance-213",
         "Huihui Inkling 2 Mini abliterated on Radiance: writing speed and waits on real coding turns (2026-12-25)",
         "Saved agent-eval conversations (Mistral 5 Nano's, on the 8 hardest tasks) sent again: six turns each, up to 800 tokens a reply, thinking at "
         "effort high; 144 replies in three passes each. The new setup is the one found on the stock Inkling, whose page shows it change by change.",
         [("run-now/hink-now/replay-hink-now-nemo-{}", "setup of 2026-12-12 (Radiance 2.9.0)", 0), ("run-best/hink-w7/replay-hink-w7-nemo-{}", "on the router (2.13.0, changed)", 1)]),
        ("gemma-4-12B-it-radiance-i8g-2.13", "radiance-gemma4-12b.md", "benchmarks/radiance-213",
         "Gemma 4 12B on Radiance: writing speed and waits on real coding turns, change by change (2026-12-25)",
         "Saved agent-eval conversations (Mistral 5 Nano's, on the 8 hardest tasks) sent again: six turns each, up to 800 tokens a reply, thinking on. "
         "Each bar adds to the one above: 144 replies in three passes for the first and the last, 48 in one for the others; a single pass is good to about \u00b15%.",
         [("run-now/gem-now/replay-gem-now-nemo-{}", "setup of 2026-12-12 (Radiance 2.9.0)", 0), ("run-look/gem-eng/replay-gem-eng-nemo-{}", "stock Radiance 2.13.0", 0),
          ("run-look/gem-cpl3/replay-gem-cpl3-nemo-{}", "+ coupled drafts", 0), ("run-look/gem-cpl5/replay-gem-cpl5-nemo-{}", "+ 5 drafts instead of 3", 0),
          ("run-look/gem-q20/replay-gem-q20-nemo-{}", "+ the drafter's odds softened", 0), ("run-best/gem-t30/replay-gem-t30-nemo-{}", "+ copied text, priced stop: as served to 2026-12-31", 1)]),
        ("mistral5-nano", "mistral5-nano-radiance.md", "benchmarks/mistral5-nano/radiance/run-20261223-speed",
         "Mistral 5 Nano: writing speed on real coding turns, change by change (2026-12-23)",
         "Saved agent-eval conversations sent again: the 8 hardest tasks, three turns each, up to 400 tokens a reply, thinking on. Each bar adds "
         "one change to the one above, except the last, another file; replies are sampled, so a single pass is good to about \u00b13%.",
         [("now", "setup of 2026-12-19", 0), ("stock-pcb", "stock Radiance 2.13.0", 0), ("coupled2", "+ coupled drafts", 0),
          ("adapt3", "+ up to 3 drafts a step", 0), ("fast", "+ copied drafts, own word list", 0),
          ("v2-q2", "+ file converted again: on the router", 1), ("fast3bit", "new settings, 3-bit build", 0)]),
        ("glimmer-1.5", "glimmer-uncensored-radiance.md", "benchmarks/glimmer-uncensored-radiance/speed-20261224/final",
         "Muse Glimmer 1.5 Uncensored: writing speed on real coding turns, change by change (2026-12-24)",
         "Saved agent-eval conversations (Mistral 5 Nano's, on the 8 hardest tasks) sent again: six turns each, up to 800 tokens a reply, thinking at "
         "effort high. Each bar adds to the one above and is 144 replies in three passes, good to about \u00b14%: the last two steps are within that.",
         [("now", "setup of 2026-12-20", 0), ("eng", "stock Radiance 2.13.0", 0), ("u2", "+ drafter's output layer at 2 bits", 0),
          ("u2-trv", "+ coupled drafts", 0), ("cand-release", "+ confidence decides how many, copied text", 0),
          ("cand", "+ the MLP cut fixed: its last setup", 1)]),
        (HUIHUI_GL, "huihui-glimmer.md", "benchmarks",
         "Muse Glimmer 1.5 abliterated by huihui-ai: writing speed on real coding turns, against the uncensored Glimmer it replaced",
         "Saved agent-eval conversations (Mistral 5 Nano's, on the 8 hardest tasks) sent again: six turns each, up to 800 tokens a reply, thinking at "
         "effort high. The same engine, format and settings; 144 replies in three passes each, good to about \u00b14%.",
         [("glimmer-uncensored-radiance/speed-20261224/final/cand", "AtomicChat's, until 2026-12-30", 0), ("huihui-glimmer/radiance/router-20261230/replay-{}", "huihui's, on the router", 1)]),
        ("neutrino-2", "neutrino-2.md", "benchmarks/neutrino-2/turns",
         "Neutrino-2 on the R9700: writing speed and waits on real coding turns, change by change (2026-12-25)",
         "Saved agent-eval conversations (Mistral 5 Nano's, on the 8 hardest tasks) sent again: six turns each, up to 800 tokens a reply, thinking at "
         "effort high, one card. Each bar adds to the one above: 48 replies in one pass, 144 in three for the last; a single pass is good to about \u00b15%.",
         [("as-published", "the port as published", 0), ("two-guesses", "+ two drawn guesses, no copied text", 0),
          ("one-op", "+ a layer as one operation", 0), ("final-{}", "+ guesses stay on the card", 1)]),
    ]:
        rows = []
        for name, label, best in rp_rows:
            names = [name.format(i) for i in (1, 2, 3)] if "{}" in name else [name + x for x in ("", "-2", "-3")]
            fs = [f for f in (f"{rp}/{n}.json" for n in names) if f in fileset]
            js = [json.loads((ROOT / f).read_text()) for f in fs]
            if js:
                gen, sec = sum(j["gen"] for j in js), sum(j["decode_s"] for j in js)
                acc = [v for j in js for k, v in j["counters"].items() if k.startswith(("radiance:draft_accepted_total", "draft_accepted_total"))]   # the second from llama.cpp's log
                steps = gen - sum(acc) if acc else None   # runs through the router have no counters
                rows.append({"label": label, "best": best, "path": fs[0], "passes": len(js), "tokens": gen, "tps": round(gen / sec, 1),
                             "ms": round(1000 * sec / steps, 1) if steps else None, "per": round(gen / steps, 2) if steps else None,
                             "warm": round(sum(j["warm_ttft"] for j in js) / len(js), 2),
                             "cold": round(sum(j["cold_prefill_tok_s"] for j in js) / len(js))})
        if len(rows) == len(rp_rows):
            measurements["replay"].append({"model": model, "also": ALSO_ON.get(rp), "doc": doc_slug(doc), "dir": rp, "title": title, "note": note, "rows": rows})

    # Neutrino-2 on smaller computers, tried on this one (benchmarks/neutrino-2/small-computers.py, neutrino-2.md)
    measurements["small"] = []
    SC = "benchmarks/neutrino-2/small-computers.json"
    if SC in fileset:
        j = json.loads((ROOT / SC).read_text())
        measurements["small"].append({"model": "neutrino-2", "doc": doc_slug("neutrino-2.md"), "path": SC, "when": j["when"],
                                      "rows": [{k: r[k] for k in ("label", "writes", "reads", "window", "outside", "card_mib", "ram_mib", "kinds")} for r in j["rows"]]})

    # Radiance's pinned prefix tier (benchmarks/radiance-prefix/prefix.py, radiance-128gb-ram.md): time to first token
    # of a ~60-100K conversation sent, pushed out of VRAM by others, then sent back; one JSON per preset and tier size
    measurements["prefixtier"] = []
    PT = "benchmarks/radiance-prefix/run-20261218"
    PT_MODELS = [("qwen4-35B-A3B-radiance-iq6r-128k", "qwen4-35B-A3B-UD-Q6_K_XL", "Qwen4-35B-A3B IQ6R, both cards"),
                 ("qwen3.8-27B-radiance-iq8r-128k", "qwen3.8-27B-Q8_0", "Qwen3.8-27B IQ8R, R9700"),
                 ("inkling-2-mini-radiance-u6e-128k", "inkling-2-mini-UD-Q8_K_XL", "Inkling-2-Mini U6E, both cards")]
    for preset, model, label in PT_MODELS:
        arms = []
        for mib in (0, 16384):
            f = f"{PT}/{preset}-p{mib}.json"
            if f in fileset:
                js = json.loads((ROOT / f).read_text())
                arms.append({"mib": mib, "path": f, "size": js["size"],
                             "steps": [{"name": x["name"], "tokens": x["prompt_tokens"], "ttft": round(x["ttft"], 2),
                                        "cached": x.get("cached")} for x in js["steps"]]})
        if len(arms) == 2:
            measurements["prefixtier"].append({"model": model, "preset": preset, "label": label, "dir": PT,
                                               "doc": doc_slug("radiance-128gb-ram.md"), "arms": arms})

    # Picture and video questions (benchmarks/picture-test/, picture-test.md): one JSON per preset and thinking level, each reply graded there
    measurements["pictures"], measurements["clips"] = [], []
    PAGE_OF = {"qwen4-35B-A3B-radiance-iq6r-256k": QWEN4_NOW, "qwen4-35B-A3B-radiance-iq8r-256k": QWEN4_8BIT, "huihui-qwen4-35B-A3B-abliterated-radiance-iq6r-256k": HUIHUI_Q4,
               "mistral5-nano-radiance-iq8r-256k": "mistral5-nano", "muse-glimmer-1.5-uncensored-radiance-iq4r-256k": "glimmer-1.5", "huihui-muse-glimmer-1.5-30B-abliterated-radiance-iq4r-256k": HUIHUI_GL, "bonsai2.5-27B-ternary-vision-256k": "bonsai2.5-27B-ternary-Q2_0-mtp",
               **{p: page for p, (page, _, _) in R213.items()}}
    PT_DIR = ROOT / "benchmarks/picture-test"
    own = [q for n in ("screens", "charts") if (PT_DIR / f"{n}.json").exists() for q in json.loads((PT_DIR / f"{n}.json").read_text())]
    set_of = {q["id"].rsplit("-", 1)[0]: q["set"] for q in own if q["set"] != "eyechart"} | {k: k for k in ("chartqa", "docvqa", "textvqa", "realworldqa")}   # picture name -> set
    sizes = next((q["sizes"] for q in own if q["set"] == "eyechart"), [])   # letter heights of the eye charts, in pixels
    for f in sorted(fileset):
        m = re.match(r"benchmarks/picture-test/results/(video/)?([^/]+)[.](none|low|medium|high)([.][^/]+)?[.]json$", f)
        if not m:
            continue
        j = json.loads((ROOT / f).read_text())
        row = {"path": f, "preset": m[2], "model": PAGE_OF.get(m[2]), "label": re.sub(r"^muse-|-radiance|-256k|-vision|-abliterated", "", m[2]), "effort": m[3], "tag": (m[4] or "").lstrip("."), "when": j["when"][:10], "sets": {}}
        if m[1]:
            for a in j["answers"]:
                x = row["sets"].setdefault(a["id"].rsplit("-", 1)[0], [0, 0]); x[0] += a.get("ok", 0); x[1] += 1
            row["alone"] = j["alone"]; measurements["clips"].append(row)
            continue
        row["letters"] = {}
        for a in j["answers"]:
            if a["id"].startswith("eyechart"):   # right codes per letter size, on a full HD and on a 4K picture
                x = row["letters"].setdefault("4k" if "4k" in a["id"] else "hd", [[z, 0, 0] for z in sizes])
                for r, ok in zip(x, a.get("ok", [0] * len(sizes))):
                    r[1] += ok; r[2] += 1
            else:
                k = set_of[a["id"].rsplit("-", 1)[0]]
                x = row["sets"].setdefault(k, [0, 0]); x[0] += a.get("ok", 0); x[1] += 1
        row["first"] = j.get("alone", {}); measurements["pictures"].append(row)

    # Video clips made with MiniMax H3 (benchmarks/video-gen/, video-gen.md): one JSON line per clip
    VG = "benchmarks/video-gen/results/h3-r9700.jsonl"
    measurements["videogen"] = [{"path": VG, **{k: j[k] for k in ("prompt", "size", "clip_s", "steps", "total_s", "step_s")}}
                                for j in map(json.loads, (ROOT / VG).read_text().splitlines()) if not j["error"]] if VG in fileset else []

    # 3D characters made by character-maker/ (character-maker.md)
    CM = "character-maker/results.json"
    measurements["characters"] = {"path": CM, **json.loads((ROOT / CM).read_text())} if CM in fileset else None

    # MoE expert count k and Eq. 4 (benchmarks/moe-eq4, moe-eq4.md): math battery rows per arm and seed,
    # KLD/PPL vs stock k=8 (llama-perplexity), decode tok/s per batch (llama-batched-bench, warm files)
    measurements["moek"] = []
    MK = "benchmarks/moe-eq4"
    MK_ARMS = [("k8", "k=8 (stock)"), ("k16eq4", "k=16 + Eq. 4"), ("k16", "k=16, renormalised"),
               ("k12eq4", "k=12 + Eq. 4"), ("k4eq4", "k=4 + Eq. 4"), ("k4", "k=4, renormalised")]
    if f"{MK}/analyze.py" in fileset:
        arms = []
        for arm, label in MK_ARMS:
            a = {"arm": arm, "label": label}
            runs = [f"{MK}/runs-mi325x/runs/{arm}-high-s{s}.jsonl" for s in (1, 2)]
            if all(p in fileset for p in runs):
                rows = [json.loads(l) for p in runs for l in (ROOT / p).read_text().splitlines() if l.strip()]
                a["acc"] = {pre or "all": round(100 * sum(r["correct"] for r in rows if r["id"].startswith(pre)) /
                                                max(1, sum(1 for r in rows if r["id"].startswith(pre))), 1)
                            for pre in ("aime25", "hmmt25", "math5", "")}
                a["correct"] = [sum(r["correct"] for r in rows if r["seed"] == s) for s in (1, 2)]
                a["n"] = len(rows) // 2
                a["tokens"] = sum(r["completion_tokens"] for r in rows)
                a["trunc"] = sum(r["finish"] == "length" for r in rows)
                a["runs"] = runs[0]
            kf = f"{MK}/kld/{arm}.txt"
            if arm == "k8":
                a["kld"], a["ppl_ratio"], a["same_top"] = 0.0, 1.0, 100.0
            elif kf in fileset:
                t = (ROOT / kf).read_text(errors="replace")
                mk = re.search(r"Mean\s+KLD:\s+(-?[\d.]+)", t)
                mp = re.search(r"Mean PPL\(Q\)/PPL\(base\)\s*:\s*([\d.]+)", t)
                ms = re.search(r"Same top p:\s*([\d.]+)", t)
                if mk and mp and ms:
                    a["kld"], a["ppl_ratio"], a["same_top"] = round(float(mk.group(1)), 4), float(mp.group(1)), float(ms.group(1))
                    a["kld_path"] = kf
            bf = f"{MK}/bench/{arm}.txt"
            if bf in fileset:
                tg = {}
                for line in (ROOT / bf).read_text(errors="replace").splitlines():
                    c = [x.strip() for x in line.strip().strip("|").split("|")]
                    if len(c) >= 8 and c[2].isdigit():
                        tg[c[2]] = float(c[7])
                a["tg"], a["bench_path"] = tg, bf
            arms.append(a)
        measurements["moek"].append({"model": "qwen4-35B-A3B-UD-IQ4_XS", "doc": doc_slug("moe-eq4.md"), "dir": MK, "arms": arms})

    # Arc B580 on ubuntulocal (arc-b580-bench.sh): llama-bench -o json, one file per backend + label
    measurements["arc"] = []
    for e in tree:
        f = e["p"]
        m = re.match(r"benchmarks/raw/arc-b580/(vulkan|sycl)-(.+)\.json$", f)
        if not m:
            continue
        try:
            rows = json.loads((ROOT / f).read_text())
        except ValueError:
            continue  # a run that died mid-write leaves truncated JSON
        if not rows:
            continue
        tests = {("pp" if r["n_prompt"] else "tg") + (f"@{r['n_depth']}" if r["n_depth"] else ""):
                 {"ts": round(r["avg_ts"], 1), "sd": round(r["stddev_ts"], 2), "n": r["n_prompt"] or r["n_gen"]}
                 for r in rows}
        r0 = rows[0]
        measurements["arc"].append({"path": f, "backend": m.group(1), "label": m.group(2),
                                    "model": r0["model_type"], "size": round(r0["model_size"] / 2**30, 2),
                                    "ncmoe": r0.get("n_cpu_moe", 0), "build": r0["build_commit"],
                                    "gpu": r0["gpu_info"], "tests": tests})

    # Qwen3-235B over llama.cpp RPC across this PC and ubuntulocal (rpc-qwen3-235b.sh): llama-bench -o json per config
    measurements["rpc"] = []
    for e in tree:
        f = e["p"]
        m = re.match(r"benchmarks/raw/rpc-qwen3-235b/([^/]+)\.json$", f)
        if not m:
            continue
        try:
            rows = json.loads((ROOT / f).read_text())
        except ValueError:
            continue  # runs killed by the OOM watchdog leave empty files
        if not rows:
            continue
        r0 = rows[0]
        measurements["rpc"].append({
            "path": f, "label": m.group(1), "model": r0["model_type"], "size": round(r0["model_size"] / 2**30, 2),
            "dev": r0["devices"], "ts": r0["tensor_split"], "ot": r0.get("tensor_buft_overrides"),
            "build": r0["build_commit"], "backends": r0["backends"],
            "tests": {("pp" if r["n_prompt"] else "tg"): {"ts": round(r["avg_ts"], 2), "sd": round(r["stddev_ts"], 2),
                                                          "n": r["n_prompt"] or r["n_gen"]} for r in rows}})

    strata = parse_strata(fileset)  # bench paths are unprefixed
    prod = next((a for a in strata["tuning"] if a["arm"] == "pw2+trim"), None)
    if prod:
        measurements["throughput"].append({
            "path": prod["path"], "folder": "qwen3.8-flash-next-IQ3_XXS-strata",
            "model": "qwen3.8-flash-next-IQ3_XXS-strata", "file": "results.json", "date": "2026-10-12",
            "flags": "Strata 0.1.43, --pipeline-windows 2, STRATA_STAGE_TRIM=1, layer_split 33, 200K, int8 KV",
            "ctx": "204800", "build": None, "gguf": "Qwen3.8-Flash-Next IQ3_XXS", "engine": "strata",
            "tg": prod["decode"], "tg_runs": prod["code"] + prod["prose"], "pp": prod["prefill"],
            "draft": None, "vram": None,
            "probe": "Strata sweep: 6 prompts (3 code, 3 prose), 1,000 tokens, temp 0; prefill on a cold 29K prompt"})
    measurements["strata"] = strata
    measurements["demos"] = [export_demo(d) for d in DEMOS if (d["root"] / ".git").exists()]
    dm = next((p for p in PROJECTS if p["id"] == "densemoe"), None)
    measurements["densemoe"] = parse_densemoe(dm["root"]) if dm and dm["id"] in tracked_by else {}
    so = next((p for p in PROJECTS if p["id"] == "strataoss"), None)
    if so and so["id"] in tracked_by and (so["root"] / "oss/FINDINGS.md").exists():
        measurements["strataoss"] = {"path": "strata-oss/oss/FINDINGS.md", "doc": doc_slug("strata-oss/oss/FINDINGS.md"),
                                     "sections": parse_findings_tables(so["root"] / "oss/FINDINGS.md"),
                                     "figures": sorted("strata-oss/" + f for f in tracked_by["strataoss"]
                                                       if re.match(r"oss/paper/fig[0-9].*[.]svg$", f))}

    ph = next((p for p in PROJECTS if p["id"] == "photon"), None)
    if ph and ph["id"] in tracked_by and (ph["root"] / "FINDINGS.md").exists():
        measurements["photon"] = {"path": "photon-scout/FINDINGS.md", "doc": doc_slug("photon-scout/FINDINGS.md"),
                                  "sections": parse_findings_tables(ph["root"] / "FINDINGS.md")}

    projects = []
    for proj in PROJECTS:
        if proj["id"] not in tracked_by:
            continue
        sub = ["--", proj["subdir"]] if proj.get("subdir") else []
        h, date, msg = (git(proj, "log", "-1", "--format=%h|%cI|%s", *sub).strip().split("|", 2) + ["", "", ""])[:3]
        projects.append({
            "id": proj["id"], "name": proj["name"], "title": proj["title"], "blurb": proj["blurb"],
            "prefix": proj["prefix"], "subdir": proj.get("subdir"), "branch": proj["branch"],
            "url": f"https://github.com/{proj['repo']}", "repo": proj["repo"],
            "commit": h, "commit_date": date, "commit_msg": msg,
            "commits": int(git(proj, "rev-list", "--count", "HEAD", *sub).strip() or 0),
            "docs": len(proj_docs[proj["id"]]),
            "files": sum(1 for e in tree if entries[e["p"]][0] is proj),
        })
    meta = {"built": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "commit": projects[0]["commit"], "commits": projects[0]["commits"], "projects": projects}

    docs_meta = [{k: d[k] for k in ("slug", "path", "title", "toc", "words", "links", "project", "gh")} for d in docs]
    (DIST / "docs").mkdir()
    for d in docs:
        (DIST / "docs" / f"{d['slug']}.html").write_text(d["html"], encoding="utf-8")
    search = [{"d": d["slug"], "i": s["id"], "t": s["title"], "x": s["text"]}
              for d in docs for s in d["sections"]]

    data = {"meta": meta, "docs": docs_meta, "files": tree, "m": measurements}
    (DIST / "data.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    (DIST / "search.json").write_text(json.dumps(search, separators=(",", ":"), ensure_ascii=False),
                                      encoding="utf-8")
    for a in ASSETS.iterdir():
        shutil.copy2(a, DIST / a.name)
    data["titles"] = write_routes(docs, measurements)
    n_routes = len(data["titles"])
    (DIST / "data.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    total = sum(p.stat().st_size for p in DIST.rglob("*") if p.is_file())
    print(f"docs={len(docs)} files={len(tree)} code={len(measurements['code'])} "
          f"tput={len(measurements['throughput'])} kld={len(measurements['kld'])} "
          f"cdn={len(measurements['cdn'])} tools={len(measurements['tools'])} fit={len(measurements['fit'])} "
          f"spec={sum(len(x['rows']) for x in measurements['spec'])} "
          f"engineab={sum(len(x['arms']) for x in measurements['engineab'])} "
          f"moek={sum(len(x['arms']) for x in measurements['moek'])} "
          f"engines={sum(len(x['arms']) for x in measurements['engines'])} "
          f"arc={len(measurements['arc'])} rpc={len(measurements['rpc'])} depth={len(measurements['depthsweep'])} "
          f"agent={sum(x['runs'] for x in measurements['agent'])} "
          f"photon={sum(len(x['tables']) for x in measurements.get('photon', {}).get('sections', []))}tables "
          f"videogen={len(measurements['videogen'])} pictures={len(measurements['pictures'])} clips={len(measurements['clips'])} "
          f"demos={','.join(f"{d['id']}:{d['files']}f/{d['bytes']/1e6:.1f}MB" for d in measurements['demos'])} "
          f"routes={n_routes} size={total/1e6:.1f}MB", file=sys.stderr)


if __name__ == "__main__":
    main()
