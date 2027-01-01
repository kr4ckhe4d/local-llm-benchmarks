"""Qwen4 models the hard parts of the costume in code, looks at the result, improves it, and a blind comparison decides whether it beats the figure's own.
costume.py CHARDIR [ROUNDS]   ->  costume/<piece>.npz for the winners, costume/report.json"""
import json, sys, os, subprocess, pathlib, time, re, inspect, threading, numpy as np
from PIL import Image, ImageDraw, ImageFont
from concurrent.futures import ThreadPoolExecutor
import llm, kit
from look import FONT
HERE = pathlib.Path(__file__).resolve().parent; fnt = ImageFont.truetype(FONT, 15)
def flat_ruler(pd, z):
    im = Image.open(pd / "flat-raw.png").convert("RGB").resize((1080, 450)); o = Image.new("RGB", (1140, 490), "white"); o.paste(im, (50, 10)); g = ImageDraw.Draw(o); lo, hi = float(z["zlo"]), float(z["zhi"]); st = 1 if hi - lo < 12 else 2 if hi - lo < 30 else 5
    for a in range(-180, 181, 30): x = 50 + (a + 180) * 3; g.line([(x, 10), (x, 460)], fill=(120, 200, 90) if a else (255, 220, 0)); g.text((x - 12, 465), str(a), fill="black", font=fnt)
    for v in range(int(np.ceil(lo / st)) * st, int(hi) + 1, st): y = 10 + 450 * (hi - v) / (hi - lo); g.line([(50, y), (1130, y)], fill=(90, 160, 210) if v else (255, 220, 0)); g.text((6, y - 8), str(v), fill="black", font=fnt)
    o.save(pd / "flat.png")
def front_ruler(pd, z):
    im = Image.open(pd / "front-raw.png").convert("RGB"); n = im.size[0]; v = json.load(open(pd / "view.json")); h = v["half"] * 100; c = (np.array(v["mid"]) - z["org"]) @ z["rot"] * 100; g = ImageDraw.Draw(im); st = 2 if h < 14 else 5 if h < 32 else 10
    for k in range(int(np.ceil((c[0] - h) / st)) * st, int(c[0] + h) + 1, st): x = n / 2 + (k - c[0]) / h * n / 2; g.line([(x, 0), (x, n)], fill=(255, 220, 0) if k == 0 else (150, 170, 60)); g.text((x + 2, n - 20), f"x{k}", fill=(0, 0, 0), font=fnt)
    for k in range(int(np.ceil((c[2] - h) / st)) * st, int(c[2] + h) + 1, st): y = n / 2 - (k - c[2]) / h * n / 2; g.line([(0, y), (n, y)], fill=(255, 220, 0) if k == 0 else (60, 130, 170)); g.text((3, y + 1), f"z{k}", fill=(0, 0, 0), font=fnt)
    im.save(pd / "ruler.png")
def doc():
    o = []
    for n, f in inspect.getmembers(kit.Kit, inspect.isfunction):
        if n.startswith("_"): continue
        s = str(inspect.signature(f)).replace("(self, ", "(").replace("(s, ", "("); o.append((inspect.getsourcelines(f)[1], f"k.{n}{s}  - {(f.__doc__ or '').strip()}"))
    return "\n".join(x for _, x in sorted(o))
EX = '''def build(k):
    k.band(-3, 3, "gold", thick=.5)
    k.ring(3.1, "old_gold", r=.35); k.ring(-3.1, "old_gold", r=.35)
    k.plate([(-35, -2.4), (35, -2.4), (22, 2.4), (-22, 2.4)], "bronze", thick=.3, lift=.5, dome=.4, rim="gold")
    k.gem(0, 0, "gem_blue", w=.9, h=1.2, lift=1.)
    for a in range(60, 301, 30):
        k.scroll(a, 0, 1.3, "gold", turn=1 if a % 60 else -1, angle=90, lift=.5)'''
def sandbox(pd, code, out):
    (pd / "code.py").write_text(code); cmd = ["bwrap", "--unshare-all", "--die-with-parent", "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--ro-bind", str(HERE / "kit.py"), "/kit/kit.py", "--bind", str(pd), "/work", "--chdir", "/work", "--setenv", "OMP_NUM_THREADS", "2", "/usr/bin/python3", "/kit/kit.py", "surf.npz", "code.py", out]
    try: r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired: return False, "ERROR the code ran for more than 60 seconds"
    s = (r.stdout + r.stderr).strip().splitlines(); s = next((x for x in s if x.startswith(("OK", "ERROR"))), s[-1] if s else "no output"); return s.startswith("OK"), s
RL = threading.Semaphore(3)
def shoot(d, nm, out, png):
    with RL: r = subprocess.run(["blender", "-b", "--factory-startup", "--python", str(HERE / "pieces.py"), "--", str(d), "shoot", f"{nm}={out}:{png}"], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(HERE)}, timeout=120)
    if not pathlib.Path(png).exists() or "PIECE shot" not in r.stdout: raise RuntimeError("no picture: " + "\n".join((r.stdout + r.stderr).splitlines()[-6:]))
def code_of(s): m = re.findall(r"```(?:python)?\s*\n(.*?)```", s, re.S); return next((x for x in reversed(m) if "def build" in x), s if "def build" in s else "")
def make(d, nm, ch, rounds):
    t0 = time.time(); pd = d / "pieces" / nm; z = np.load(pd / "surf.npz"); part = ch["parts"][int(z["part"])]; flat_ruler(pd, z); front_ruler(pd, z); held = part["kind"] == "held"; lo, hi = z["lo"], z["hi"]; R = z["R"]; rep = dict(piece=nm, part=part["name"], on=str(z["bone"]))
    crop = pd / "picture.png"; box = ch.get("boxes", {}).get(part["name"])
    if box: im = Image.open(d / "picture.png"); w, h = im.size; x0, y0, x1, y1 = box; px, py = (x1 - x0) * .15 + 15, (y1 - y0) * .15 + 15; c = im.crop((max(0, int((x0 - px) * w / 1000)), max(0, int((y0 - py) * h / 1000)), min(w, int((x1 + px) * w / 1000)), min(h, int((y1 + py) * h / 1000)))); k = 760 / max(c.size); c.resize((max(28, int(c.size[0] * k)), max(28, int(c.size[1] * k))), Image.LANCZOS).save(crop)
    else: Image.open(d / "picture.png").save(crop)
    pic = lambda p: llm.img(str(p))
    a = llm.ask_json([pic(crop), pic(pd / "old.png"), pic(pd / "flat.png"), f"""{ch['summary']} First picture: the original picture, cut out around the "{part['name']}" ({part['where']}; {part['colour']}). Second: one piece of a rough 3D figure made from it, supposed to be (one of) the {part['name']}. Third: the surface of only that piece, unrolled. Is that piece really (part of) the {part['name']}, and what is it built from? Is it "made" (bands, cuffs, straps, belts, plain plates, buckles, rings, a blade, a staff, a bag: shapes one can build from simple forms) or "sculpted" (a mask, a face, an animal, a skull, or carved relief all over, which simple forms can't match)? If any large part of it is a face or carved relief, it is sculpted. JSON: {{"right": true or false, "work": "made" or "sculpted", "built_from": "materials, bands, edges, ornaments, in up to 60 words"}}"""], check=lambda a: [] if isinstance(a, dict) and isinstance(a.get("right"), bool) and a.get("built_from") and a.get("work") in ("made", "sculpted") else ["needs right, work (made or sculpted) and built_from"], think=True, tag=f"{nm}-look")
    rep.update(a)
    if not a["right"]: rep["result"] = "wrong piece, left alone"; return rep
    if a["work"] == "sculpted": rep["result"] = "sculpted, the figure's own kept"; return rep
    shape = (f"It is a held thing: the surface tools are of no use here, use the tools that work free in space. It reaches from x {lo[0]:.0f} to {hi[0]:.0f}, y {lo[1]:.0f} to {hi[1]:.0f}, z {lo[2]:.0f} to {hi[2]:.0f} cm. The hand stays where it is, so keep the grip in the same place. Measured outline, as height z: from x to x (the bend of the shape shows in how the middle moves): " + "; ".join(f"{s_[0]:.0f}: {s_[1]:.1f} to {s_[3]:.1f}" for s_ in z["slices"]) + ". Follow it closely." if held else
        f"It sits on the {str(z['bone'])} bone, goes from z = {float(z['zlo']):.1f} to {float(z['zhi']):.1f} cm, and its surface is {np.median(R):.1f} cm from the axis in the middle ({R.min():.1f} to {R.max():.1f}). Where the third picture is black the piece has no surface: don't build there. Below your shapes the old surface stays visible, pressed smooth, so cover it with a band or plates in the right material first, and put the ornaments on top of that.")
    ask = f"""Build the "{part['name']}" of this character as a crisp, detailed 3D model in Python, with the kit below.
{ch['summary']}
Pictures: 1. the original picture, cut out around it: this is what it should look like. 2. the rough 3D figure's version, seen straight on, with a ruler in centimetres (x, z). 3. the rough version's surface unrolled: across = angle a in degrees, up = height z in centimetres.
What it is built from: {a['built_from']}
{shape}
{kit.__doc__.split('with.')[1].strip()}
Tools:
{doc()}
k.zlo, k.zhi, k.height are the limits. Materials: {", ".join(m for m in kit.MATS if not m.startswith("rgb"))}, or an (r, g, b) tuple from 0 to 1.
Example of a simple bracelet:
```python
{EX}
```
Match the colours and the darkness of the original picture: old metal is dark and dull, and an (r, g, b) tuple helps where no material fits. Read the positions of bands, edges, stones and ornaments off pictures 2 and 3 and use those angles and heights. Real pieces have layers: a base, raised edges, rows of studs, carved scrolls, stones in settings. Use loops for repeated things. Only numpy (np) and math are there, no imports. Write one function build(k) in one ```python block."""
    ms = [llm.user(pic(crop), pic(pd / "ruler.png"), pic(pd / "flat.png"), ask)]; best = None; log = []
    for r in range(rounds + 1):
        ok = False
        for t in range(4):
            s = llm.chat(ms, think=True, tag=f"{nm}-code{r}"); code = code_of(s); ok, msg = sandbox(pd, code, f"v{r}.npz") if code else (False, "ERROR no python block with def build(k)"); log.append(msg); ms.append({"role": "assistant", "content": s})
            if ok: break
            ms.append(llm.user(msg + "\nFix that and send the whole code again."))
        if not ok: break
        png = pd / f"v{r}.png"; shoot(d, nm, str(pd / f"v{r}.npz"), str(png)); best = r; (pd / f"v{r}.py").write_text(code)
        if r < rounds: ms.append(llm.user(pic(png), pic(pd / f"v{r}-front.png"), pic(crop), f"{msg}. The first two pictures show your piece on the figure, from an angle and straight on; the third is the original picture again. Compare them closely: what is missing, in the wrong place, the wrong size or colour, floating, or too plain? Improve it and send the whole code again."))
    rep["log"] = log
    if best is None: rep["result"] = "no working code"; return rep
    # which version is best, old one included; asked in two orders, so that the place in the row doesn't decide
    def pick(A, B, i):
        v = []
        for x, y in ((A, B), (B, A)): v.append([x, y][llm.ask_json([pic(crop), pic(x), pic(y), f"First picture: the original picture of a \"{part['name']}\" ({a['built_from']}). Then two 3D versions of it, 1 and 2, on the same figure. Which one would a demanding art director keep: closer to the original in shape, place and colour, and better made? Anything the original shows that is missing, and bits that hang in the air, count heavily against a version. Ignore the rest of the figure. JSON: {{\"better\": 1 or 2, \"why\": \"one sentence\"}}"], check=lambda q: [] if isinstance(q, dict) and q.get("better") in (1, 2) else ["better must be 1 or 2"], think=True, tag=f"{nm}-judge{i}")["better"] - 1])
        return v
    top = best
    for r in range(best - 1, -1, -1):
        if pick(pd / f"v{r}.png", pd / f"v{top}.png", f"v{r}v{top}").count(pd / f"v{r}.png") == 2: top = r
    v = pick(pd / "old.png", pd / f"v{top}.png", "old").count(pd / f"v{top}.png"); rep.update(version=top, votes=v, seconds=round(time.time() - t0), result="new one kept" if v == 2 else "the figure's own kept")
    return rep
if __name__ == "__main__":
    d = pathlib.Path(sys.argv[1]); rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 2; llm.LOG = str(d / "qwen-costume"); ch = json.load(open(d / "character.json")); ns = json.load(open(d / "pieces" / "now.json")); P = sorted({ch["parts"][int(np.load(d / "pieces" / q / "surf.npz")["part"])]["name"] for q in ns}); t = time.time()
    if not ns: json.dump([], open(d / "costume.json", "w")); print("COSTUME nothing hard to build"); sys.exit()
    # a pair worn on the limbs: a "piece" of it on the trunk is a wrong label
    info = {q: np.load(d / "pieces" / q / "surf.npz") for q in ns}; limb = lambda q: str(info[q]["bone"]).startswith(("Left", "Right")); ns = [q for q in ns if limb(q) or not any(limb(o) and int(info[o]["part"]) == int(info[q]["part"]) for o in ns)]
    ok = lambda b: isinstance(b, list) and len(b) == 4 and all(isinstance(x, (int, float)) for x in b) and b[0] < b[2] and b[1] < b[3]
    ch["boxes"] = llm.ask_json([llm.img(str(d / "picture.png")), f"Where in this picture are these parts of the character? {json.dumps(P)}. Give one box for each, [x0, y0, x1, y1], from 0 to 1000 across and down; for a pair, the one that is seen best. JSON object with exactly these names as keys."], check=lambda a: [f"needs a box for {p}" for p in P if not ok(a.get(p))], think=True, tag="boxes")
    def safe(n):
        try: r = make(d, n, ch, rounds)
        except BaseException as e: r = dict(piece=n, result=f"stopped: {type(e).__name__}: {e}"[:400])
        print("COSTUME", n, "-", r["result"], f"votes {r.get('votes')}/2, version {r.get('version')}, {r.get('seconds')} s", flush=True); return r
    with ThreadPoolExecutor(4) as ex: out = list(ex.map(safe, ns))
    json.dump(out, open(d / "costume.json", "w"), indent=1); print(f"COSTUME done in {time.time() - t:.0f} s, {sum(r['result'] == 'new one kept' for r in out)} of {len(out)} new pieces kept")
