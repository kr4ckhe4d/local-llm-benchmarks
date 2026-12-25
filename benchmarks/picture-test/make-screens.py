#!/usr/bin/env python3
"""make-screens.py: eight made-up screenshots (terminal, editor, table, settings, code review, dashboard, phone, 4K desktop) and six eye charts, drawn by headless Chrome from HTML, into screens/.
screens.json gets the questions; pictures and answers come from the same data here, so every answer is known exactly, and nothing in them is on the internet for a model to have learnt."""
import html, json, random, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

D = Path(__file__).resolve().parent; O = D / "screens"; O.mkdir(exist_ok=True); E = html.escape; pages, qs = {}, []
SANS, MONO = "'Noto Sans','DejaVu Sans',sans-serif", "'DejaVu Sans Mono',monospace"


def page(name, w, h, body, css="", scale=1): pages[name] = (w, h, f"<!doctype html><meta charset=utf-8><style>*{{box-sizing:border-box}}body{{margin:0;width:{w}px;height:{h}px;overflow:hidden;font:14px {SANS}}}{css}</style>{body}", scale)
def ask(pic, *items): qs.extend({"id": f"{pic}-{i + 1}", "set": "screens", "pic": f"{pic}.png", "q": q, "a": a if isinstance(a, list) else [a], **(k[0] if k else {})} for i, (q, a, *k) in enumerate(items))


# 1 terminal: a failed test run
term = '''<b class=g>dev@build-07</b>:<b class=c>~/orders</b>$ pytest -q tests/test_pricing.py
....F..s.F                                                               [100%]
=================================== FAILURES ===================================
______________________________ test_bulk_discount ______________________________

    def test_bulk_discount():
        cart = make_cart(qty=48, unit=Decimal("12.40"))
<b>&gt;       assert total(cart) == Decimal("505.92")</b>
<b class=r>E       AssertionError: assert Decimal('595.20') == Decimal('505.92')</b>

<b class=r>tests/test_pricing.py</b>:73: AssertionError
______________________________ test_tax_rounding _______________________________

    def test_tax_rounding():
        cart = make_cart(qty=3, unit=Decimal("9.99"), region="AU-WA")
&gt;       assert tax(cart) == Decimal("3.00")

tests/test_pricing.py:91:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

    def tax(cart):
<b>&gt;       rate = RATES[cart.region]</b>
<b class=r>E       KeyError: 'AU-WA'</b>

<b class=r>src/orders/tax.py</b>:118: KeyError
=========================== short test summary info ============================
<b class=r>FAILED</b> tests/test_pricing.py::test_bulk_discount - AssertionError: assert Decimal('595.20') == Decimal('505.92')
<b class=r>FAILED</b> tests/test_pricing.py::test_tax_rounding - KeyError: 'AU-WA'
<b class=r>2 failed</b>, <b class=g>7 passed</b>, <b class=y>1 skipped</b> in 3.86s
<b class=g>dev@build-07</b>:<b class=c>~/orders</b>$ <span style="background:#ddd">&nbsp;</span>'''
page("terminal", 1440, 900, f"<div style='height:30px;background:#3a3d45;color:#ccc;text-align:center;line-height:30px;font-size:13px'>dev@build-07: ~/orders</div><pre>{term}</pre>",
     f"body{{background:#1e2127;color:#d5d8df}}pre{{font:13px/1.45 {MONO};margin:12px 16px}}.r{{color:#e06c75}}.g{{color:#98c379}}.c{{color:#61afef}}.y{{color:#e5c07b}}")
ask("terminal", ("Which key was missing in the KeyError?", "AU-WA"), ("On which line of src/orders/tax.py did the KeyError happen?", "118"), ("What value did total(cart) return in test_bulk_discount?", ["595.20", "595.2", "Decimal('595.20')"]),
    ("How many tests passed?", "7"), ("What is the host name in the shell prompt?", "build-07"))

# 2 editor
code = """export interface RetryOptions {
  maxAttempts: number;
  baseDelayMs: number;
  jitter: 'none' | 'full' | 'equal';
}

const DEFAULTS: RetryOptions = {
  maxAttempts: 6,
  baseDelayMs: 250,
  jitter: 'equal',
};

export async function withRetry<T>(
  job: () => Promise<T>,
  opts: Partial<RetryOptions> = {},
): Promise<T> {
  const o = { ...DEFAULTS, ...opts };
  for (let attempt = 1; attempt < o.maxAttempts; attempt++) {
    try {
      return await job();
    } catch (err) {
      if (!isRetryable(err)) throw err;
      await sleep(delayFor(attempt, o));
    }
  }
  throw new RetryExhausted(o.maxAttempts);
}

function delayFor(attempt: number, o: RetryOptions): number {
  const cap = o.baseDelayMs * 2 ** attempt;
  return o.jitter === 'none' ? cap : Math.random() * cap;
}""".splitlines()
tree = ["▾ src", "&nbsp;&nbsp;▾ queue", "&nbsp;&nbsp;&nbsp;&nbsp;index.ts", "&nbsp;&nbsp;&nbsp;&nbsp;queue.ts", "&nbsp;&nbsp;&nbsp;&nbsp;<b style='color:#fff'>retry.ts</b>", "&nbsp;&nbsp;&nbsp;&nbsp;worker.ts", "&nbsp;&nbsp;▸ storage", "▸ tests", "package.json", "tsconfig.json"]
page("editor", 1600, 1000, "<div class=side><p>EXPLORER</p>" + "".join(f"<div>{t}</div>" for t in tree) + "</div><div class=tabs><span>queue.ts</span><span class=on>retry.ts ●</span><span>worker.ts</span></div><div class=code>"
     + "".join(f"<div{' class=cur' if n == 47 else ''}><i>{n}</i>{E(l) or '&nbsp;'}</div>" for n, l in enumerate(code, 31)) + "</div><div class=bar><span>⎇ feature/backoff-jitter*</span><span>⊗ 3&nbsp; ⚠ 5</span><span style='margin-left:auto'>Ln 47, Col 29</span><span>Spaces: 2</span><span>UTF-8</span><span>TypeScript</span></div>",
     f"body{{background:#1e1e1e;color:#d4d4d4}}.side{{position:absolute;left:0;top:0;bottom:24px;width:240px;background:#252526;padding:8px 14px;font-size:13px;line-height:24px}}.side p{{margin:0;color:#999;font-size:11px}}.tabs{{position:absolute;left:240px;top:0;right:0;height:36px;background:#2d2d2d;display:flex}}.tabs span{{padding:8px 18px;color:#999;font-size:13px}}.tabs .on{{background:#1e1e1e;color:#fff}}.code{{position:absolute;left:240px;top:46px;right:0;font:14px/23px {MONO};white-space:pre}}.code i{{display:inline-block;width:56px;text-align:right;margin-right:22px;color:#6e7681;font-style:normal}}.cur{{background:#2a2d2e}}.bar{{position:absolute;left:0;right:0;bottom:0;height:24px;background:#007acc;color:#fff;font-size:12px;display:flex;gap:20px;padding:3px 12px}}")
ask("editor", ("What is the default value of baseDelayMs?", ["250", "250 ms", "250ms"]), ("Which git branch does the status bar show?", ["feature/backoff-jitter", "feature/backoff-jitter*"]), ("On which line number is RetryExhausted thrown?", ["56", "line 56"]),
    ("How many errors (not warnings) does the status bar report?", "3"), ("With the default options, how many times at most does withRetry call job()?", ["5", "5 times"]))

# 3 a table
R = random.Random(20261225); names = ["Banksia Foods", "Coral Bay Tours", "Dune Logistics", "Emu Point Marine", "Fremantle Glass", "Gascoyne Growers", "Harbour Light Cafe", "Ironbark Joinery", "Jarrah Records", "Karri Outdoors", "Lancelin Kites", "Marri Dental", "Northcliffe Timber", "Osprey Charter"]
stat = ["Paid", "Overdue", "Sent", "Paid", "Paid", "Draft", "Overdue", "Paid", "Sent", "Paid", "Overdue", "Paid", "Sent", "Overdue"]; num = R.sample(range(20380, 20480), 14); amt = [R.randrange(18000, 990000) / 100 for _ in names]
due = [f"{R.randrange(1, 29)} {R.choice(['Nov', 'Dec', 'Jan'])} {2026}" for _ in names]; due = [d.replace("Jan 2026", "Jan 2027") for d in due]; col = {"Paid": "#d9f2e1;color:#146c38", "Overdue": "#fde0de;color:#a11c12", "Sent": "#dfeafd;color:#1d4fa3", "Draft": "#ececec;color:#555"}
page("table", 1440, 900, "<h2>Invoices</h2><div class=f><span>All customers ▾</span><span>Any status ▾</span><span>Search…</span><b>+ New invoice</b></div><table><tr><th>Number<th>Customer<th>Due<th>Status<th style='text-align:right'>Amount</tr>"
     + "".join(f"<tr><td>INV-{n}<td>{c}<td>{d}<td><em style='background:{col[s]}'>{s}</em><td style='text-align:right'>${a:,.2f}</tr>" for n, c, d, s, a in zip(num, names, due, stat, amt)) + "</table><p style='color:#777;font-size:12px'>14 invoices</p>",
     "body{padding:22px 40px;background:#fff;color:#222}h2{margin:4px 0 14px}.f{display:flex;gap:12px;margin-bottom:14px;font-size:13px}.f span{border:1px solid #ccc;border-radius:6px;padding:6px 12px;color:#555}.f b{margin-left:auto;background:#2456c7;color:#fff;border-radius:6px;padding:7px 14px}table{width:100%;border-collapse:collapse;font-size:13px}th{text-align:left;color:#666;border-bottom:2px solid #ddd;padding:9px 10px}td{border-bottom:1px solid #eee;padding:12px 10px}em{font-style:normal;border-radius:9px;padding:2px 9px;font-size:12px}")
top = max(range(14), key=lambda i: amt[i])
ask("table", (f"What is the amount of invoice INV-{num[8]}?", [f"${amt[8]:,.2f}", f"{amt[8]:.2f}"]), ("How many invoices have the status Overdue?", "4"), ("Which customer has the invoice with the largest amount?", names[top]), (f"When is invoice INV-{num[4]} due?", due[4]),
    (f"What is the status of the invoice of {names[12]}?", "Sent"))

# 4 settings
sw = [("Automatic updates", 1), ("Send usage data", 0), ("Start at login", 1), ("Hardware acceleration", 0), ("Show seconds in the clock", 1)]
page("settings", 1200, 820, "<div class=s><b>Settings</b>" + "".join(f"<p{' class=on' if t == 'General' else ''}>{t}</p>" for t in ("Account", "General", "Appearance", "Network", "Privacy", "About")) + "</div><div class=m><h2>General</h2>"
     + "".join(f"<div class=r><span>{t}</span><i class='t{v}'><u></u></i></div>" for t, v in sw) + "<div class=r><span>Update channel</span><span>○ Stable &nbsp;&nbsp; <b>◉ Beta</b> &nbsp;&nbsp; ○ Nightly</span></div><div class=r><span>Theme</span><span class=sel>Follow system ▾</span></div>"
     "<div class=r><span>Cache limit</span><span class=sel>12 GB</span></div><div style='margin-top:30px;display:flex;gap:14px;justify-content:flex-end'><span class=btn>Restore defaults</span><span class='btn dis'>Save changes</span></div></div>",
     "body{background:#f4f5f7;color:#222;font-size:15px}.s{position:absolute;left:0;top:0;bottom:0;width:230px;background:#e6e8ec;padding:22px 16px}.s p{margin:8px 0;padding:8px 12px;border-radius:7px}.s .on{background:#fff}.m{position:absolute;left:230px;right:0;padding:22px 44px}.r{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #dcdfe4;padding:17px 0}i{width:46px;height:26px;border-radius:13px;display:block;position:relative}i u{position:absolute;top:3px;width:20px;height:20px;border-radius:10px;background:#fff}.t1{background:#2f7ef6}.t1 u{right:3px}.t0{background:#b9bec7}.t0 u{left:3px}.sel{border:1px solid #bbb;background:#fff;border-radius:6px;padding:5px 12px}.btn{border:1px solid #888;border-radius:7px;padding:9px 18px;background:#fff}.dis{color:#aaa;border-color:#ccc;background:#eee}")
ask("settings", ("Which update channel is selected?", "Beta"), ("Which switches are turned off? Name them, separated by a comma.", ["Send usage data", "Hardware acceleration"], {"all": True, "not": [t for t, v in sw if v]}), ("How many of the five switches are on?", "3"),
    ("Which of the two buttons is greyed out?", "Save changes"), ("What is the cache limit?", ["12 GB", "12GB"]))

# 5 a code review
diff = [(" ", 14, 14, "spec:"), ("-", 15, "", "  replicas: 3"), ("+", "", 15, "  replicas: 5"), (" ", 16, 16, "  strategy:"), (" ", 17, 17, "    type: RollingUpdate"), ("+", "", 18, "    rollingUpdate:"), ("+", "", 19, "      maxUnavailable: 1"), (" ", 18, 20, "  template:"),
        (" ", 19, 21, "    spec:"), (" ", 20, 22, "      containers:"), (" ", 21, 23, "        - name: api"), ("-", 22, "", "          image: registry.local/api:4.18.2"), ("+", "", 24, "          image: registry.local/api:4.19.0"), (" ", 23, 25, "          env:"), (" ", 24, 26, "            - name: DB_POOL"),
        (" ", 25, 27, "              value: \"24\""), ("-", 26, "", "          timeout: 30s"), ("+", "", 28, "          timeout: 45s"), (" ", 27, 29, "          resources:"), (" ", 28, 30, "            limits:"), ("-", 29, "", "              memory: 768Mi"), ("+", "", 31, "              memory: 1536Mi")]
bub = "<div class=b><b>mira-k</b> <small>2 hours ago</small><br>Is 45s enough for the cold start? The last incident report says 52s on the small nodes.</div>"
page("review", 1400, 900, "<h3>Raise API limits before the sale <small>#2871</small></h3><div class=h>deploy/api.yaml <span style='color:#1a7f37'>+6</span> <span style='color:#cf222e'>−4</span></div><div class=d>"
     + "".join(f"<div class='l {dict(zip('+- ', ('a', 'x', 'n')))[k]}'><i>{o}</i><i>{n}</i><s>{k}</s>{E(t)}</div>" + (bub if t.endswith("45s") else "") for k, o, n, t in diff) + "</div>",
     f"body{{padding:16px 34px;background:#fff;color:#1f2328}}h3 small{{color:#777;font-weight:400}}.h{{border:1px solid #d0d7de;background:#f6f8fa;padding:9px 14px;font:13px {MONO};border-radius:6px 6px 0 0}}.d{{border:1px solid #d0d7de;border-top:0}}.l{{font:13px/24px {MONO};white-space:pre}}.l i{{display:inline-block;width:46px;text-align:right;color:#8c959f;font-style:normal;padding-right:10px}}.l s{{text-decoration:none;display:inline-block;width:22px;text-align:center}}.a{{background:#e6ffec}}.x{{background:#ffebe9}}.b{{margin:8px 60px;border:1px solid #d0d7de;border-radius:6px;padding:10px 14px;font-size:14px;line-height:1.5}}.b small{{color:#777}}")
ask("review", ("What was the timeout before this change?", ["30s", "30 s", "30 seconds"]), ("How many replicas are there after this change?", ["5", "5 replicas"]), ("How long did the cold start take on the small nodes according to the comment?", ["52s", "52 s", "52 seconds"]), ("Who wrote the comment?", "mira-k"),
    ("What is the memory limit after this change?", ["1536Mi", "1536 Mi"]))

# 6 a dashboard with a line chart
hrs = list(range(0, 25, 2)); today = [42, 35, 31, 48, 95, 150, 176, 214, 188, 160, 131, 90, 60]; yest = [50, 44, 40, 52, 88, 121, 140, 139, 133, 128, 118, 96, 72]
line = lambda v: " ".join(f"{70 + i * 72},{330 - y * 1.25:.0f}" for i, y in enumerate(v))  # noqa: E731
svg = "<svg width=980 height=380>" + "".join(f"<line x1=70 x2=934 y1={330 - y * 1.25} y2={330 - y * 1.25} stroke=#e5e7eb /><text x=60 y={334 - y * 1.25} text-anchor=end font-size=12 fill=#777>{y}k</text>" for y in range(0, 251, 50)) + "".join(f"<text x={70 + i * 72} y=352 text-anchor=middle font-size=12 fill=#777>{h:02d}:00</text>" for i, h in enumerate(hrs)) \
      + f"<polyline points='{line(yest)}' fill=none stroke=#9ca3af stroke-width=2 stroke-dasharray='6 5' /><polyline points='{line(today)}' fill=none stroke=#2563eb stroke-width=3 /></svg>"
ends = [("/v1/orders", "118 ms"), ("/v1/search", "264 ms"), ("/v1/export", "1,930 ms"), ("/v1/login", "87 ms"), ("/v1/images", "402 ms")]
page("dashboard", 1600, 1000, "<div class=al>⚠ Queue “emails” is 14 minutes behind</div><div class=k>" + "".join(f"<div><small>{t}</small><b>{v}</b><span style='color:{c}'>{x}</span></div>" for t, v, x, c in (("Requests per minute", "18,420", "▲ 6.2%", "#15803d"), ("Error rate", "0.84%", "▼ 0.11 pts", "#15803d"), ("p95 latency", "312 ms", "▲ 41 ms", "#b91c1c"), ("Active users", "2,915", "▼ 3.8%", "#b91c1c")))
     + f"</div><div style='display:flex;gap:20px'><div class=p><b>Requests per hour</b> &nbsp; <span style='color:#2563eb'>— today</span> &nbsp; <span style='color:#6b7280'>- - yesterday</span><br>{svg}</div><div class=p style='flex:1'><b>Slowest endpoints (p95)</b>" + "".join(f"<div class=e><span>{a}</span><span>{b}</span></div>" for a, b in ends) + "</div></div>",
     f"body{{background:#f3f4f6;color:#111827;padding:24px 34px}}.al{{background:#fef3c7;border:1px solid #f59e0b;border-radius:8px;padding:12px 16px;margin-bottom:20px}}.k{{display:grid;grid-template-columns:repeat(4,1fr);gap:20px;margin-bottom:20px}}.k div,.p{{background:#fff;border-radius:10px;padding:18px 20px}}.k small{{display:block;color:#6b7280;margin-bottom:6px}}.k b{{font-size:28px;margin-right:10px}}.e{{display:flex;justify-content:space-between;border-bottom:1px solid #eee;padding:13px 0;font:13px {MONO}}}")
ask("dashboard", ("What is the p95 latency on the card at the top?", ["312 ms", "312"]), ("Which queue is behind, and by how many minutes? Answer as: name, minutes.", ["emails", "14"], {"all": True}), ("Which endpoint is the slowest in the list?", ["/v1/export", "v1/export"]), ("At what hour does today's line peak in the chart?", ["14:00", "14", "2 pm", "14h"]),
    ("About how many thousand requests does yesterday's dashed line show at 08:00?", "88", {"tol": 0.14}))

# 7 a phone
dep = [("09:21", "Joondalup", "3", "On time"), ("09:26", "Midland", "6", "Delayed 7 min"), ("09:34", "Armadale", "2", "On time"), ("09:42", "Fremantle", "7", "On time"), ("09:47", "Ellenbrook", "5", "Cancelled"), ("09:55", "Mandurah", "8", "Delayed 12 min"), ("10:02", "Airport", "4", "On time")]
page("phone", 430, 932, "<div class=t><span>9:17</span><span>▂▄▆ 5G &nbsp; 63%</span></div><h2>Departures</h2><p style='color:#777;margin:0 20px 12px'>Perth Central · Fri 25 Dec</p>"
     + "".join(f"<div class=d><b>{t}</b><span>{n}<br><small style='color:{'#b91c1c' if s[0] in 'DC' else '#15803d'}'>{s}</small></span><em>Plat {p}</em></div>" for t, n, p, s in dep) + "<div class=n><span>Home</span><b>Departures</b><span>Tickets</span><span>More</span></div>",
     "body{background:#fff;color:#111}.t{display:flex;justify-content:space-between;padding:12px 24px;font-weight:600;font-size:14px}h2{margin:14px 20px 4px;font-size:26px}.d{display:flex;align-items:center;gap:18px;padding:15px 20px;border-bottom:1px solid #eee}.d b{font-size:20px;width:64px}.d span{flex:1;font-size:16px}.d em{font-style:normal;background:#eef2ff;border-radius:6px;padding:5px 10px;font-size:13px}.n{position:absolute;bottom:0;left:0;right:0;display:flex;justify-content:space-around;border-top:1px solid #ddd;padding:16px 0 26px;font-size:12px}", 2)
ask("phone", ("From which platform does the train to Fremantle leave?", ["7", "Platform 7", "Plat 7"]), ("Where was the cancelled train going?", "Ellenbrook"), ("At what time will the delayed train to Midland leave?", ["09:33", "9:33"]), ("What is the battery level of the phone?", ["63%", "63"]), ("How many of the listed trains are on time?", "4"))

# 8 a 4K desktop with ordinary text
files = [("backup-2026-10.tar.zst", "44.7 GB", "31 Oct 2026"), ("backup-2026-11.tar.zst", "48.3 GB", "30 Nov 2026"), ("camera-roll", "—", "12 Dec 2026"), ("fonts-licensed.zip", "212.6 MB", "3 Sep 2026"), ("garden-plan.odg", "1.9 MB", "19 Dec 2026"), ("invoices-q4.ods", "318 KB", "22 Dec 2026"), ("kitchen-quote.pdf", "2.4 MB", "8 Dec 2026"), ("recipes.md", "61 KB", "24 Dec 2026"), ("soil-test.csv", "7.2 KB", "17 Nov 2026"), ("tide-tables.pdf", "884 KB", "1 Dec 2026")]
L = random.Random(7); lg = [f"2026-12-25 07:{m:02d}:{L.randrange(60):02d} {lv:<5} {tx}" for m, lv, tx in [(2, "INFO", "scheduler started, 6 workers"), (4, "INFO", "job thumbs-8812 done in 14.2 s"), (5, "WARN", "disk /srv at 91 percent"), (9, "INFO", "job thumbs-8813 done in 13.7 s"), (11, "ERROR", "job mail-377 failed: E4071 relay refused"), (12, "INFO", "job mail-377 queued again, try 2 of 5"), (15, "INFO", "job index-90 done in 88.0 s"), (18, "WARN", "clock skew 340 ms against ntp3"), (21, "INFO", "job mail-377 done in 2.1 s"), (24, "INFO", "idle")]]
cal = [("09:00", "Stand-up"), ("10:30", "Dentist, 14 Walter Rd"), ("13:00", "Lunch with Priya"), ("15:30", "Quarterly review"), ("18:45", "Swimming lesson, lane 4")]
page("desktop4k", 3840, 2160, "<div class=w style='left:60px;top:80px;width:1000px;height:640px'><p>Files — /home/shared</p><table>" + "".join(f"<tr{' class=on' if n == 'kitchen-quote.pdf' else ''}><td>{n}<td>{s}<td>{d}" for n, s, d in files) + "</table></div>"
     + "<div class=w style='left:1300px;top:700px;width:1100px;height:560px'><p>worker.log</p><pre>" + "\n".join(lg) + "</pre></div><div class=w style='left:2700px;top:180px;width:820px;height:520px'><p>Calendar — Friday 25 December</p><table>" + "".join(f"<tr><td style='width:90px'>{t}<td>{n}" for t, n in cal) + "</table></div>"
     + "<div class=w style='left:300px;top:1300px;width:900px;height:420px'><p>Notes</p><div style='padding:14px 18px;line-height:1.7'>Router password is on the fridge.<br>Order 18 m of 25 mm reticulation pipe.<br>Bin night is Tuesday this week.<br>Car service booked for 14 January, 8:15 am.</div></div><div style='position:absolute;left:0;right:0;bottom:0;height:44px;background:#1f2937;color:#e5e7eb;text-align:right;padding:12px 24px;font-size:16px'>Wi-Fi: Karragullen-5G &nbsp;&nbsp; 07:26</div>",
     f"body{{background:linear-gradient(135deg,#0f766e,#1e3a8a);font-size:16px}}.w{{position:absolute;background:#fff;color:#1f2937;border-radius:10px;overflow:hidden;box-shadow:0 10px 40px #0006}}.w p{{margin:0;background:#e5e7eb;padding:9px 16px;font-size:15px;font-weight:600}}td{{padding:11px 18px}}table{{width:100%;border-collapse:collapse}}.on{{background:#2563eb;color:#fff}}pre{{font:15px/1.9 {MONO};margin:12px 18px}}")
ask("desktop4k", ("How large is the file backup-2026-11.tar.zst?", ["48.3 GB", "48.3GB"]), ("Which error code did job mail-377 fail with?", "E4071"), ("At what time is the quarterly review?", "15:30"), ("Which file is selected (highlighted) in the file list?", "kitchen-quote.pdf"), ("What is the name of the Wi-Fi network?", "Karragullen-5G"))

# eye charts: a code of eight characters at each letter size, on a picture the size of a full HD screenshot and on one the size of a 4K screen
SIZES = [32, 24, 18, 15, 13, 11, 9, 8]
for k in range(6):
    big = k > 2; name = f"eyechart{'4k-' if big else ''}{k % 3 + 1}"; r = random.Random(500 + k); codes = ["".join(r.choice("ACDEFGHJKLMNPRTUVWXY3479") for _ in range(8)) for _ in SIZES]
    page(name, 3840 if big else 1920, 2160 if big else 1080, "".join(f"<div style='position:absolute;left:{r.randrange(200, 1300) * (1 + big)}px;top:{(70 + i * 120) * (1 + big)}px;font-size:{s}px;letter-spacing:.06em'>{c}</div>" for i, (s, c) in enumerate(zip(SIZES, codes))), "body{background:#fff;color:#111}")
    qs.append({"id": name, "set": "eyechart", "pic": f"{name}.png", "sizes": SIZES, "a": codes, "q": "This picture shows eight codes of eight characters each (capital letters and digits), one below the other, each smaller than the one above. "
               "Write the eight codes from top to bottom, one per line and nothing else. Write ? for a code you cannot read."})


def shoot(n):
    w, h, doc, scale = pages[n]
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "p.html").write_text(doc)
        subprocess.run(["google-chrome-stable", "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={t}/c", f"--force-device-scale-factor={scale}", f"--window-size={w},{h}", f"--screenshot={O / (n + '.png')}", f"file://{t}/p.html"], capture_output=True, timeout=90)


with ThreadPoolExecutor(4) as p: list(p.map(shoot, pages))
(D / "screens.json").write_text(json.dumps(qs, indent=1, ensure_ascii=False) + "\n"); print(len(pages), "pictures,", sum(q["set"] == "screens" for q in qs), "questions and", 8 * 6, "codes")
