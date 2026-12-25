#!/usr/bin/env python3
"""X image: Neutrino-2 on small computers (neutrino-2.md, 2026-12-25). The speeds are read from ../small-computers.json, the published port's from ../processor-bench.txt.
Needs a Chrome or Chromium: make-infographic.py [OUT.png]"""
import html, json, pathlib, re, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "neutrino-2-small-x.png").resolve()
R = {r["label"]: r for r in json.loads((HERE.parent / "small-computers.json").read_text())["rows"]}
published = float(re.search(r"as published, with guesses: writes ([\d.]+)", (HERE.parent / "processor-bench.txt").read_text())[1])
gb = lambda mib: f"{mib / 1024:.1f} GB"
rows = [("No graphics card", "8 cores, llama.cpp port as published", published, "", True)]
rows += [(name, note, R[label]["writes"], f"{gb(R[label]['card_mib'])} + {gb(R[label]['ram_mib'])}" if R[label]["card_mib"] else f"{gb(R[label]['ram_mib'])} RAM", False) for name, note, label in (
    ("No graphics card", "8 cores with AVX-512", "no card, 8 cores with AVX-512"),
    ("No graphics card", "4 cores, AVX2 only", "no card, 4 cores with AVX2"),
    ("3 GB graphics card", "", "3 GB card"), ("4 GB graphics card", "", "4 GB card"), ("6 GB graphics card", "", "6 GB card"), ("8 GB graphics card", "", "8 GB card"))]
top = max(r[2] for r in rows); e = html.escape
body = "".join(f"""<div class="row"><div><span class="name">{e(name)}</span>{f'<span class="note">{e(note)}</span>' if note else ''}</div>
  <div class="plot"><div class="bar{' old' if old else ''}" style="width:{max(0.6, 100 * v / top):.2f}%"></div><div class="big">{f'{v:.0f}' if v >= 10 else f'{v:.1f}'}</div></div>
  <div class="mem">{e(mem)}</div></div>""" for name, note, v, mem, old in rows)
page = f"""<!doctype html><meta charset="utf-8"><style>
:root {{ --surface:#fff; --ink:#191919; --ink2:#5c5c5c; --line:#e4e4e4; --series:#257de0; --old:#9aa3ad; }}
* {{ box-sizing:border-box; margin:0 }}
body {{ width:1600px; height:900px; background:var(--surface); color:var(--ink); font-family:Inter,"Noto Sans",system-ui,sans-serif; padding:44px 52px 32px; display:flex; flex-direction:column }}
h1 {{ font-size:56px; line-height:1.1; letter-spacing:-.02em; font-weight:750 }}
.sub {{ font-size:28px; color:var(--ink2); margin-top:10px }} .sub b {{ color:var(--ink); font-weight:650 }}
.head,.row {{ display:grid; grid-template-columns:470px 1fr 218px; column-gap:34px }}
.head {{ font-size:22px; line-height:1.2; color:var(--ink2); margin-top:26px; padding-bottom:10px; align-items:end }} .head div:last-child {{ text-align:right }}
.rows {{ flex:1; display:flex; flex-direction:column }}
.row {{ flex:1; border-top:1.5px solid var(--line); align-items:center }}
.name {{ font-size:30px; font-weight:700; letter-spacing:-.01em; line-height:1.15; display:block }}
.note {{ font-size:22px; color:var(--ink2); display:block; line-height:1.2 }}
.plot {{ display:flex; align-items:center; gap:14px; padding-right:96px }} .bar {{ height:30px; background:var(--series); border-radius:0 4px 4px 0; flex:none }} .bar.old {{ background:var(--old) }}
.big {{ font-size:40px; font-weight:700; line-height:1; letter-spacing:-.02em }}
.mem {{ font-size:25px; color:var(--ink2); text-align:right; white-space:nowrap }}
.foot {{ border-top:1.5px solid var(--line); padding-top:14px; font-size:21px; line-height:1.4; color:var(--ink2); display:flex; justify-content:space-between; gap:40px }}
.foot b {{ color:var(--ink); font-weight:650; white-space:nowrap }}
</style><body><h1>A 26B model with no graphics card: {R['no card, 8 cores with AVX-512']['writes']:.0f} tok/s</h1>
<div class="sub"><b>FermionResearch/Neutrino-2</b>, 4.8 GB, experts at 1.34 bits a weight, on a patched llama.cpp</div>
<div class="head"><div>Computer</div><div>Writing speed, tokens a second</div><div>Memory it uses<br>(card + RAM)</div></div>
<div class="rows">{body}</div>
<div class="foot"><div>Measured on one PC: Ryzen 7 9800X3D, and an R9700 limited to that much memory. Real small PCs will be slower.<br>Six short requests each (top row: two), thinking off. Fine for chat and small scripts, weak at real coding.</div><div style="text-align:right"><b>covfefe.au/doc/neutrino-2</b><br>@kr4ckhe4d</div></div>"""
chrome = next(c for c in map(shutil.which, ("google-chrome-stable", "google-chrome", "chromium")) if c)
with tempfile.TemporaryDirectory() as d:
    p = pathlib.Path(d) / "x.html"; p.write_text(page)
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={d}/c", "--force-device-scale-factor=2", "--window-size=1600,900",
                    f"--screenshot={OUT}", p.as_uri()], check=True, capture_output=True, timeout=60)
for r in rows: print(f"{r[0]:20} {r[1]:40} {r[2]:6.1f} tok/s  {r[3]}")
print(OUT)
