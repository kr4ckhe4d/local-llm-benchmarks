#!/usr/bin/env python3
"""X image: four local models as coding agents, agent-eval's 8 hardest tasks x3 with thinking on (agent-eval.md, 2026-12-23).
Every score, time and token count is read from results/*/results.jsonl. Needs a Chrome or Chromium: make-infographic.py [OUT.png]"""
import html, json, pathlib, shutil, statistics as st, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "agent-eval-thinking-x.png").resolve()
MODELS = [  # results label, name, Hugging Face repo, note after the repo, quant, file size in GB
    ("qwen4-35B-A3B-iq6r-think", "Qwen4 35B-A3B", "gostar77/qwen4-35b-a3b-iq6r-radiance", "", "IQ6R", 52),
    ("mistral5-nano-iq8r-think", "NemoChonk Nano 95B-A7B", "mistralai/NemoChonk-Nano-95B-A7B-Preview", "self-converted", "IQ8R + MXFP4 experts", 59),
    ("deepseek-v41-1214-rad-think", "DeepSeek V4.1 Flash 1214", "Pearcenator/DeepSeek-V4.1-Flash-1214-IQR-V4-1.83bpw-RAD", "", "IQR-V4, 1.83 bpw", 254),
    ("cascade3-30B-A3B-iq6r-think", "Nemotron Cascade 3 30B-A3B", "kr4ckhe4d/Nemotron-Labs-Cascade-3-30B-A3B-Radiance-IQ6R", "", "IQ6R", 26),
]
rows = []
for label, name, repo, note, quant, gb in MODELS:
    R = [json.loads(l) for l in open(HERE.parent / "results" / label / "results.jsonl") if l.strip()]
    ok = {(r["task"], r["repeat"]): r["pass"] for r in R}
    assert len(R) == len(ok) == 24, (label, len(R))
    rows.append(dict(name=name, repo=repo, note=note, quant=quant, gb=gb, ok=ok, solved=sum(ok.values()), min=st.mean(r["wall_s"] for r in R) / 60,
                     tok=st.mean(r["completion_tokens"] for r in R) / 1000, done=sum(bool(r["claimed"]) and not r["false_claim"] for r in R)))
tasks = sorted({t for r in rows for t, _ in r["ok"]}); assert len(tasks) == 8
top = max(r["min"] for r in rows)
e = html.escape


def cells(r):
    return "".join('<span class="g">' + "".join(f'<i class="{"p" if r["ok"][(t, k)] else "f"}"></i>' for k in (1, 2, 3)) + "</span>" for t in tasks)


body = "".join(f"""<div class="row">
  <div><div class="name">{e(r['name'])}</div><div class="repo">{e(r['repo'])}{f' <em>({e(r["note"])})</em>' if r['note'] else ''}</div>
    <div class="quant"><b>{e(r['quant'])}</b> &nbsp;{r['gb']} GB file</div></div>
  <div><div class="big">{r['solved']}<small>/24</small></div><div class="cells">{cells(r)}</div></div>
  <div><div class="big">{r['min']:.1f}<small> min</small></div><div class="track"><div class="bar" style="width:{100 * r['min'] / top:.1f}%"></div></div></div>
  <div><div class="big">{r['tok']:.1f}<small>K</small></div></div>
  <div><div class="big">{r['done']}<small>/24</small></div></div>
</div>""" for r in rows)
page = f"""<!doctype html><meta charset="utf-8"><style>
:root {{ --surface:#fff; --ink:#191919; --ink2:#5c5c5c; --line:#e4e4e4; --series:#257de0; --off:#dfe3e8; }}
* {{ box-sizing:border-box; margin:0 }}
body {{ width:1600px; height:900px; background:var(--surface); color:var(--ink); font-family:Inter,"Noto Sans",system-ui,sans-serif; padding:44px 52px 32px; display:flex; flex-direction:column }}
h1 {{ font-size:56px; line-height:1.1; letter-spacing:-.02em; font-weight:750 }}
.sub {{ font-size:28px; color:var(--ink2); margin-top:10px }}
.head,.row {{ display:grid; grid-template-columns:646px 297px 200px 118px 100px; justify-content:space-between }}
.head {{ font-size:22px; line-height:1.2; color:var(--ink2); margin-top:24px; padding-bottom:12px; align-items:end }}
.rows {{ flex:1; display:flex; flex-direction:column }}
.row {{ flex:1; border-top:1.5px solid var(--line); align-content:center; align-items:start }}
.name {{ font-size:36px; font-weight:700; letter-spacing:-.01em; line-height:1.1 }}
.repo {{ font-size:22.5px; color:var(--ink2); margin-top:4px; white-space:nowrap; letter-spacing:-.01em }} .repo em {{ font-style:normal }}
.quant {{ font-size:25px; color:var(--ink2); margin-top:4px }} .quant b {{ color:var(--ink); font-weight:650 }}
.big {{ font-size:44px; font-weight:700; line-height:1; letter-spacing:-.02em }} .big small {{ font-size:23px; font-weight:500; color:var(--ink2); letter-spacing:0 }}
.cells {{ display:flex; gap:7px; margin-top:13px }} .g {{ display:flex; gap:2px }} .g i {{ width:9px; height:22px; border-radius:2px; display:block }}
.p {{ background:var(--series) }} .f {{ background:var(--off) }}
.track {{ margin-top:13px; height:22px }} .bar {{ height:22px; background:var(--series); border-radius:0 4px 4px 0 }}
.foot {{ border-top:1.5px solid var(--line); padding-top:14px; font-size:21px; line-height:1.4; color:var(--ink2); display:flex; justify-content:space-between; gap:40px }}
.foot b {{ color:var(--ink); font-weight:650; white-space:nowrap }}
</style><body><h1>NemoChonk ties Qwen4 as a local coding agent</h1>
<div class="sub">8 hard bug-fix tasks, 3 runs each, thinking on. Hidden tests decide what counts as solved.</div>
<div class="head"><div>Model, Hugging Face repo, quant</div><div>Runs solved<br>(grey block = failed run)</div><div>Average time<br>per run</div><div>Tokens<br>per run</div><div>Stopped<br>by itself</div></div>
<div class="rows">{body}</div>
<div class="foot"><div>Run on Radiance with an RX 9070 XT 16 GB + Radeon AI PRO R9700 32 GB and 128 GB of RAM.<br>With 24 runs each, even 24 against 20 solved can still be luck (p = 0.11).</div><div style="text-align:right"><b>covfefe.au/agent</b><br>@kr4ckhe4d</div></div>"""
chrome = next(c for c in map(shutil.which, ("google-chrome-stable", "google-chrome", "chromium")) if c)
with tempfile.TemporaryDirectory() as d:
    p = pathlib.Path(d) / "x.html"; p.write_text(page)
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={d}/c", "--force-device-scale-factor=2", "--window-size=1600,900",
                    f"--screenshot={OUT}", p.as_uri()], check=True, capture_output=True, timeout=60)
for r in rows:
    print(f"{r['name']:28} {r['solved']}/24  {r['min']:.1f} min  {r['tok']:.1f}K tok  done {r['done']}/24")
print(OUT)
