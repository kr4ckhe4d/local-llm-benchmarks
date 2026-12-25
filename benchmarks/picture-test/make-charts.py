#!/usr/bin/env python3
"""make-charts.py: eight made-up charts and diagrams without value labels, drawn as SVG by headless Chrome into charts/, questions and answers into charts.json. Same idea as make-screens.py:
the numbers are invented here, so the answers are exact. "tol" is the relative error allowed when a value has to be read off an axis."""
import json, math, random, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

D = Path(__file__).resolve().parent; O = D / "charts"; O.mkdir(exist_ok=True); pages, qs = {}, []
W, H, X0, Y0, X1, Y1 = 1200, 760, 90, 110, 1150, 670; C = ["#2a6fdb", "#e8811a", "#2e9e5b", "#8a4bc9"]
T = lambda x, y, s, a="middle", z=16, f="#444", w=400: f"<text x='{x:.1f}' y='{y:.1f}' text-anchor='{a}' font-size='{z}' fill='{f}' font-weight='{w}'>{s}</text>"  # noqa: E731
def pic(name, title, body): pages[name] = f"<!doctype html><meta charset=utf-8><style>body{{margin:0;background:#fff}}text{{font-family:'Noto Sans','DejaVu Sans',sans-serif}}</style><svg width={W} height={H}>{T(40, 48, title, 'start', 24, '#111', 700)}{body}</svg>"
def ask(p, *items): qs.extend({"id": f"{p}-{i + 1}", "set": "charts", "pic": f"{p}.png", "q": q, "a": a if isinstance(a, list) else [a], **(k[0] if k else {})} for i, (q, a, *k) in enumerate(items))
def yaxis(lo, hi, step): return (lambda v: Y1 - (v - lo) / (hi - lo) * (Y1 - Y0)), "".join(f"<line x1={X0} x2={X1} y1={Y1 - (v - lo) / (hi - lo) * (Y1 - Y0):.1f} y2={Y1 - (v - lo) / (hi - lo) * (Y1 - Y0):.1f} stroke='#ddd'/>" + T(X0 - 12, Y1 - (v - lo) / (hi - lo) * (Y1 - Y0) + 5, v, "end") for v in range(lo, hi + 1, step))
def legend(names, x=X0, y=82): return "".join(f"<rect x={x + i * 170} y={y - 13} width=16 height=16 fill='{C[i]}'/>" + T(x + i * 170 + 24, y, n, "start") for i, n in enumerate(names))


rain = [16, 21, 24, 46, 92, 148, 163, 129, 84, 51, 27, 7]; mon = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(); y, g = yaxis(0, 180, 20); bw = (X1 - X0) / 12
pic("bars", "Rainfall by month (mm)", g + "".join(f"<rect x={X0 + i * bw + 14:.1f} y={y(v):.1f} width={bw - 28:.1f} height={Y1 - y(v):.1f} fill='{C[0]}'/>" + T(X0 + (i + .5) * bw, Y1 + 26, mon[i]) for i, v in enumerate(rain)))
ask("bars", ("Which month had the most rain?", ["July", "Jul"]), ("About how many mm of rain fell in May?", "92", {"tol": .06}), ("In how many months did more than 100 mm fall?", ["3", "three"]), ("Which month had the least rain?", ["December", "Dec"]))

ser = {"Alder": [100, 104, 109, 118, 126, 131, 142, 150, 149, 155, 163], "Birch": [100, 98, 95, 99, 107, 121, 137, 158, 171, 176, 188], "Cedar": [100, 110, 122, 119, 112, 104, 99, 96, 101, 107, 109], "Dogwood": [100, 101, 99, 103, 105, 110, 107, 113, 119, 118, 124]}
y, g = yaxis(80, 200, 20); sx = lambda i: X0 + 30 + i * (X1 - X0 - 60) / 10  # noqa: E731
pic("lines", "Timber prices, 2016 = 100", g + legend(ser) + "".join(T(sx(i), Y1 + 26, 2016 + i) for i in range(11)) + "".join(f"<polyline fill=none stroke='{C[k]}' stroke-width=3 points='{' '.join(f'{sx(i):.1f},{y(v):.1f}' for i, v in enumerate(s))}'/>" for k, s in enumerate(ser.values())))
ask("lines", ("Which timber had the highest price index in 2026?", "Birch"), ("In which year does Birch stand above Alder for the first time?", "2023"), ("About what was Cedar's index in 2018?", "122", {"tol": .04}), ("What colour is the line for Dogwood?", ["purple", "violet"]))

shop = {"North": [34, 41, 38, 52], "East": [47, 36, 44, 49], "South": [22, 29, 57, 61], "West": [55, 48, 31, 26]}; y, g = yaxis(0, 70, 10); gw = (X1 - X0) / 4
pic("grouped", "Units sold by store and quarter", g + legend(shop) + "".join(T(X0 + (q + .5) * gw, Y1 + 26, f"Q{q + 1}") + "".join(f"<rect x={X0 + q * gw + 30 + k * 52:.1f} y={y(s[q]):.1f} width=46 height={Y1 - y(s[q]):.1f} fill='{C[k]}'/>" for k, s in enumerate(shop.values())) for q in range(4)))
ask("grouped", ("Which store sold the most units in Q3?", "South"), ("In which quarter did East sell the fewest units?", ["Q2", "second quarter"]), ("About how many units did West sell in Q1?", "55", {"tol": .05}), ("Which store sold fewer units in every quarter than in the quarter before?", "West"))

part = [("Heating", 37), ("Hot water", 21), ("Cooking", 8), ("Fridge", 11), ("Lighting", 6), ("Other", 17)]; PC = C + ["#d43f5e", "#8d99a6"]; a, b = -math.pi / 2, ""; cx, cy, r = 420, 400, 270
for (n, v), c in zip(part, PC):
    e = a + v / 100 * 2 * math.pi; b += f"<path d='M{cx},{cy} L{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f} A{r},{r} 0 {int(v > 50)} 1 {cx + r * math.cos(e):.1f},{cy + r * math.sin(e):.1f} Z' fill='{c}' stroke='#fff' stroke-width=2 />"; a = e
pic("pie", "Where the household's power goes", b + "".join(f"<rect x=820 y={250 + i * 46} width=20 height=20 fill='{c}'/>" + T(852, 266 + i * 46, n, "start", 18) for i, ((n, _), c) in enumerate(zip(part, PC))))
ask("pie", ("Which slice is the largest?", "Heating"), ("About what percentage does Hot water take?", "21", {"tol": .2}), ("Which slice is the smallest?", "Lighting"), ("Which slice is the third largest?", "Other"))

rnd = random.Random(11); y, g = yaxis(200, 800, 100); px = lambda p: X0 + (p - 20) / 100 * (X1 - X0)  # noqa: E731
pts = [(p, 255 + p * 3.1 + rnd.uniform(-45, 45)) for p in [rnd.uniform(26, 96) for _ in range(24)]]; pts = [(p, min(k, 575)) for p, k in pts] + [(70, 640), (88, 655), (104, 630)]
lab = [("Vento S", 34, 470), ("Marlin GT", 113, 520), ("Quokka", 58, 740), ("Tern 2", 92, 260)]
pic("scatter", "Electric cars: price and range", g + T(X0, 88, "Range (km)", "start") + T(X1, Y1 + 56, "Price (thousand dollars)", "end") + "".join(T(px(p), Y1 + 26, p) for p in range(20, 121, 20)) + "".join(f"<circle cx={px(p):.1f} cy={y(k):.1f} r=6 fill='#8d99a6'/>" for p, k in pts) + "".join(f"<circle cx={px(p):.1f} cy={y(k):.1f} r=8 fill='{C[1]}'/>" + T(px(p) + 14, y(k) + 5, n, "start", 16, "#111", 600) for n, p, k in lab))
ask("scatter", ("Which labelled car has the longest range?", "Quokka"), ("Which labelled car is the most expensive?", "Marlin GT"), ("About what range in km does the Vento S have?", "470", {"tol": .05}), ("How many cars (dots) have a range above 600 km?", ["4", "four"]))

days = "Monday Tuesday Wednesday Thursday Friday Saturday".split(); hrs = list(range(8, 18)); base = [[34, 48, 60, 55, 12, 40, 45, 38, 30, 22], [40, 58, 79, 62, 14, 47, 50, 41, 33, 24], [30, 44, 55, 51, 11, 38, 43, 36, 28, 20], [33, 50, 58, 53, 13, 41, 47, 39, 31, 23], [28, 41, 49, 44, 10, 31, 30, 24, 18, 12], [6, 11, 16, 14, 5, 9, 8, 6, 4, 3]]
shade = lambda v: "#%02x%02x%02x" % tuple(round(q + (p - q) * v / 80) for p, q in zip((8, 48, 107), (240, 246, 255)))  # noqa: E731
pic("heatmap", "Support calls by weekday and hour", "".join(T(180 + j * 84 + 41, 105, f"{h}:00", z=15) for j, h in enumerate(hrs)) + "".join(T(166, 160 + i * 84, d, "end") + "".join(f"<rect x={180 + j * 84} y={115 + i * 84} width=82 height=82 fill='{shade(v)}'/>" for j, v in enumerate(r)) for i, (d, r) in enumerate(zip(days, base)))
    + "".join(f"<rect x={180 + k * 6} y=650 width=6 height=20 fill='{shade(k)}'/>" for k in range(81)) + "".join(T(180 + v * 6 + 3, 692, v, z=15) for v in range(0, 81, 20)) + T(690, 666, "calls per hour", "start", 15))
ask("heatmap", ("On which weekday and at what hour did the most calls come in?", ["Tuesday", "10"], {"all": True}), ("Which weekday had the fewest calls overall?", "Saturday"), ("At which hour are there few calls on every weekday from Monday to Friday, between two busy times?", ["12:00", "12", "noon"]), ("About how many calls came in on Monday at 9:00?", "48", {"tol": .25}))

box = lambda x, y, s, f="#e8f0fe": f"<rect x={x - 95} y={y - 32} width=190 height=64 rx=9 fill='{f}' stroke='#345' stroke-width=2 />" + T(x, y + 6, s)  # noqa: E731
dia = lambda x, y, s: f"<path d='M{x},{y - 58} L{x + 112},{y} L{x},{y + 58} L{x - 112},{y} Z' fill='#fff4d6' stroke='#345' stroke-width=2 />" + T(x, y + 6, s)  # noqa: E731
arr = lambda *p: f"<polyline points='{' '.join(f'{a},{b}' for a, b in p)}' fill=none stroke='#345' stroke-width=2.5 marker-end='url(#a)'/>"  # noqa: E731
pic("flow", "How an order leaves the warehouse", "<defs><marker id=a viewBox='0 0 10 10' refX=9 refY=5 markerWidth=8 markerHeight=8 orient=auto><path d='M0,0 L10,5 L0,10 z' fill='#345'/></marker></defs>"
    + arr((255, 180), (323, 180)) + arr((515, 180), (586, 180)) + arr((812, 180), (893, 180)) + arr((990, 212), (990, 332)) + arr((700, 238), (700, 353)) + arr((605, 385), (517, 385)) + arr((420, 353), (420, 214)) + arr((990, 448), (990, 583)) + arr((878, 390), (835, 390), (835, 583))
    + box(160, 180, "Order comes in") + box(420, 180, "Check stock") + dia(700, 180, "In stock?") + box(990, 180, "Pack and weigh") + dia(990, 390, "Over 20 kg?") + box(700, 385, "Order from maker") + box(420, 385, "Wait 3 days") + box(990, 617, "Freight truck", "#e3f6e8") + box(770, 617, "Parcel post", "#e3f6e8")
    + T(850, 168, "yes") + T(722, 290, "no") + T(1014, 520, "yes") + T(857, 378, "no"))
ask("flow", ("Which step comes right after \"Order from maker\"?", "Wait 3 days"), ("How does an order of 25 kg leave the warehouse?", ["Freight truck", "Freight"]), ("To which step does the arrow from \"Wait 3 days\" lead?", "Check stock"), ("How many diamond-shaped decisions are in the diagram?", ["2", "two"]))

job = [("Design", 1, 3), ("Foundations", 3, 5), ("Frame", 5, 8), ("Plumbing", 7, 9), ("Roof", 8, 10), ("Wiring", 6, 11), ("Painting", 11, 13)]; wk = lambda w: 230 + (w - 1) * 72  # noqa: E731
pic("gantt", "House build, by week", "".join(f"<line x1={wk(w)} x2={wk(w)} y1=110 y2=660 stroke='#ddd'/>" + (T(wk(w) + 36, 100, f"W{w}") if w < 13 else "") for w in range(1, 14)) + "".join(T(214, 157 + i * 76, n, "end", 17) + f"<rect x={wk(s) + 2} y={130 + i * 76} width={(e - s) * 72 - 4} height=42 rx=6 fill='{C[i % 4]}'/>" for i, (n, s, e) in enumerate(job)))
ask("gantt", ("In which week does the roof work start?", ["8", "W8", "week 8"]), ("Which job takes the longest?", "Wiring"), ("Which jobs are under way in week 7? Name them, separated by commas.", ["Frame", "Plumbing", "Wiring"], {"all": True, "not": ["Design", "Foundations", "Roof", "Painting"]}), ("Which job starts right after the wiring is finished?", "Painting"))


def shoot(n):
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "p.html").write_text(pages[n]); subprocess.run(["google-chrome-stable", "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={t}/c", f"--window-size={W},{H}", f"--screenshot={O / (n + '.png')}", f"file://{t}/p.html"], capture_output=True, timeout=90)


with ThreadPoolExecutor(4) as p: list(p.map(shoot, pages))
(D / "charts.json").write_text(json.dumps(qs, indent=1, ensure_ascii=False) + "\n"); print(len(pages), "pictures,", len(qs), "questions; dots above 600 km:", sum(k > 600 for _, k in pts) + sum(k > 600 for _, _, k in lab))
