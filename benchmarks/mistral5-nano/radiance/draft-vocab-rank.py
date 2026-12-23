#!/usr/bin/env python3
"""A draft word list for NemoChonk Nano, ranked on this machine's own kind of text.

    uv run --with 'tokenizers<0.23' python -I draft-vocab-rank.py TOKENIZER.json GENERAL-LIST.txt OUT.txt

Radiance's coupled MTP drafting proposes only from the first draft-vocab-rows (49,152) ids of this list, so a token
outside it can never be drafted; the full head still checks every token, so the list cannot change the output. The ids
are ranked by a blend of three frequency tables: what other models wrote in this repo's agent-eval runs (thinking,
replies, tool calls), git-tracked source and docs under ~/code, and a published general list (rank turned into a
Zipf-like share). NemoChonk's own runs are left out of the ranking and used to score it: the share of the tokens it
wrote that the list can draft.
"""
import collections, glob, json, os, subprocess, sys
from pathlib import Path

from tokenizers import Tokenizer

tok, general, out = Tokenizer.from_file(sys.argv[1]), [int(x) for x in open(sys.argv[2])], sys.argv[3]
RES = Path(__file__).resolve().parents[2] / "agent-eval/results"; OWN = "mistral5"
EXT = {".py", ".ts", ".tsx", ".js", ".jsx", ".c", ".h", ".cpp", ".hpp", ".rs", ".go", ".sh", ".md", ".yaml", ".yml",
       ".toml", ".json", ".html", ".css", ".sql", ".java", ".kt", ".lua", ".txt"}
PER_REPO, PER_FILE = 6_000_000, 60_000


def count(texts):
    c, batch, size = collections.Counter(), [], 0
    for t in texts:
        batch.append(t); size += len(t)
        if size > 4_000_000:
            for e in tok.encode_batch(batch, add_special_tokens=False): c.update(e.ids)
            batch, size = [], 0
    for e in tok.encode_batch(batch, add_special_tokens=False) if batch else []: c.update(e.ids)
    return c


def said(path):
    for x in json.load(open(path)).get("log", []):
        if "turn" in x:
            yield (x.get("reasoning") or "") + (x.get("content") or "") + "".join(
                c["function"]["name"] + (c["function"].get("arguments") or "") for c in x.get("tool_calls") or [])


runs = glob.glob(str(RES / "*/runs/*.json"))
own = [f for f in runs if OWN in Path(f).parts[-3]]; others = [f for f in runs if f not in set(own)]
if os.environ.get("STRICT"):  # score on tasks no ranked run has seen
    tasks = {Path(f).stem.rsplit("-r", 1)[0] for f in own if "think" in f}; own = [f for f in own if "think" in f]
    others = [f for f in others if Path(f).stem.rsplit("-r", 1)[0] not in tasks]


def code():
    for g in glob.glob(os.path.expanduser("~/code/*/.git")):
        root, used = Path(g).parent, 0
        for f in subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, text=True).stdout.split("\0"):
            p = root / f
            if p.suffix.lower() not in EXT or "node_modules" in f or f.endswith((".lock", "lock.json", ".min.js")): continue
            if str(root).endswith("local-llm-benchmarks") and OWN in f: continue
            try: t = p.read_text(errors="strict")[:PER_FILE]
            except (OSError, UnicodeDecodeError): continue
            used += len(t); yield t
            if used > PER_REPO: break


agents, source, held = count(t for f in others for t in said(f)), count(code()), count(t for f in own for t in said(f))
zipf = {i: 1 / (r + 10) for r, i in enumerate(general)}
A, S, Z = sum(agents.values()), sum(source.values()), sum(zipf.values())
score = collections.Counter()
for table, total, weight in ((agents, A, 0.5), (source, S, 0.3), (zipf, Z, 0.2)):
    for i, n in table.items(): score[i] += weight * n / total
ranked = [i for i, _ in score.most_common()]
Path(out).write_text("".join(f"{i}\n" for i in ranked))
n = sum(held.values())
print(f"ranked on {A:,} agent tokens and {S:,} source tokens; scored on {n:,} tokens NemoChonk wrote")
for name, lst in (("general list", general), ("this list", ranked)):
    pos = {i: r for r, i in enumerate(lst)}
    print(f"{name:13}", "  ".join(f"top {k}: {100 * sum(c for i, c in held.items() if pos.get(i, 10**9) < k) / n:.2f}%" for k in (16384, 32768, 49152, 65536, 98304)))
