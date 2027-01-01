"""Qwen4 says what every patch of the figure is: one of the parts in the character file. CHARDIR -> labels.npz"""
import numpy as np, json, sys, time, io, base64
from PIL import Image, ImageDraw
from concurrent.futures import ThreadPoolExecutor
import llm
def run(d, workers=6, tidy=False):
    t0 = time.time(); z = np.load(d + "/patches.npz"); ch = json.load(open(d + "/character.json")); P, C, area, TW, N = z["P"], z["C"], z["area"], z["TW"], z["N"]; nP = P.max() + 1; V = ("front", "back", "left", "right"); G = {v: z["face_" + v] for v in V}; ids = {v: np.where(G[v] >= 0, P[G[v]], -1) for v in V}; n = ids["front"].shape[0]
    A = {v: np.asarray(Image.open(f"{d}/{v}.png").convert("RGB").resize((n, n), Image.LANCZOS)) / 255. for v in V}; A = {v: np.clip(a ** .62 * 1.05, 0, 1) for v, a in A.items()}; cnt = np.array([[(ids[v] == p).sum() for v in V] for p in range(nP)]); parts = ch["parts"]; names = [p["name"] for p in parts]
    if not any(p["kind"] == "skin" for p in parts): parts.append(dict(name="skin", kind="skin", where="wherever skin shows", colour="")); names.append("skin")
    menu = "\n".join(f"{i + 1}. {p['name']} ({p['kind']}; {p['where']}; {p['colour']})" for i, p in enumerate(parts))
    def pic(p, v):
        m = ids[v] == p; a = A[v]; grey = a.mean(-1, keepdims=True) * .35 + .5; e = np.zeros_like(m); e[1:] |= m[1:] != m[:-1]; e[:, 1:] |= m[:, 1:] != m[:, :-1]; e |= np.roll(e, 1, 0) | np.roll(e, 1, 1)
        full = np.where(m[..., None], a, grey); full[e] = (1, 0, 1); j, i = np.where(m); cy, cx = int(np.median(j)), int(np.median(i)); r = int(np.clip(max(j.max() - j.min(), i.max() - i.min()) * .7, 45, 160)); y0, x0 = np.clip(cy - r, 0, n - 2 * r), np.clip(cx - r, 0, n - 2 * r); b = a.copy(); b[e] = (1, 0, 1); crop = Image.fromarray((b[y0:y0 + 2 * r, x0:x0 + 2 * r] * 255).astype(np.uint8)).resize((600, 600), Image.LANCZOS)
        im = Image.new("RGB", (1210, 600), "white"); im.paste(Image.fromarray((full * 255).astype(np.uint8)).resize((600, 600), Image.LANCZOS), (0, 0)); im.paste(crop, (610, 0)); q = io.BytesIO(); im.save(q, "PNG"); return v, {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(q.getvalue()).decode()}}
    def ask(p, v, think=False):
        v, im = pic(p, v); q = f"""A 3D figure: {ch['summary']} Seen from {'its ' + v + ' side' if v in ('left', 'right') else 'the ' + v}. One patch of its surface is outlined in magenta: in the whole figure on the left (the patch in colour, the rest grey), and enlarged on the right. Which part of the character is the area INSIDE the magenta outline?
{menu}
If the patch covers two parts, choose the one that fills most of it. Answer with JSON: {{"part": number}}"""
        ok = lambda a: [] if isinstance(a, dict) and isinstance(a.get("part"), int) and 1 <= a["part"] <= len(parts) else ["part must be one of the numbers"]
        return llm.ask_json([im, q], check=ok, think=think, temperature=None if think else 0, tag="patch", max_tokens=12000)["part"] - 1
    seen = [p for p in range(nP) if cnt[p].max() >= 12]
    def decide(p):   # two quick looks from different sides; where they disagree, a slow one
        o = np.argsort(-cnt[p]); a = ask(p, V[o[0]])
        if cnt[p][o[1]] < 12: return p, (ask(p, V[o[0]], True) if area[P == p].sum() > .012 * area.sum() else a), 1
        b = ask(p, V[o[1]]); return p, (a if a == b else ask(p, V[o[0]], True)), int(a != b)
    if tidy: R = {p: int(x) for p, x in enumerate((lambda q: q['raw'] if 'raw' in q.files else q['patch'])(np.load(d + '/labels.npz')))}; slow = 0
    else:
        with ThreadPoolExecutor(workers) as ex: RR = list(ex.map(decide, seen))
        R = {p: a for p, a, _ in RR}; slow = sum(c for *_, c in RR)
    lab = np.array([R.get(p, -1) for p in range(nP)]); raw = lab.copy()
    # patches nobody can see take the label of what touches them most
    E = np.sort(np.concatenate([TW[:, [0, 1]], TW[:, [1, 2]], TW[:, [2, 0]]]), 1); ef = np.tile(np.arange(len(P)), 3); key = E[:, 0].astype(np.int64) * (TW.max() + 1) + E[:, 1]; o = np.argsort(key, kind="stable"); s = np.where(key[o][1:] == key[o][:-1])[0]; a, b = P[ef[o][s]], P[ef[o][s + 1]]
    for _ in range(6):
        for p in np.where(lab < 0)[0]:
            q = np.r_[b[a == p], a[b == p]]; q = lab[q[q != p]]; q = q[q >= 0]
            if len(q): lab[p] = np.bincount(q).argmax()
    fz = np.load(d + '/fit.npz'); hi_ = [str(x) for x in fz['names']].index('Head'); hd = fz['M'][hi_, :3, 3] + fz['M'][hi_, :3, 1] / np.linalg.norm(fz['M'][hi_, :3, 1]) * .05
    cp = np.array([C[P == p].mean(0) for p in range(nP)])
    for p in np.where(lab < 0)[0]: g = np.where(lab >= 0)[0]; lab[p] = lab[g[np.linalg.norm(cp[g] - cp[p], axis=1).argmin()]]
    # hard parts come whole: scraps far smaller than the main piece are folds and shadows, and go to what surrounds them
    nP_ = np.unique(np.r_[a * nP + b, b * nP + a]); na, nb_ = nP_ // nP, nP_ % nP; ar = np.bincount(P, area, nP); moved = 0
    for k, p in enumerate(parts):
        if p["kind"] not in ("hard", "held"): continue
        g = np.arange(nP); m = (lab[na] == k) & (lab[nb_] == k)
        for _ in range(nP): h_ = g.copy(); np.minimum.at(h_, na[m], g[nb_[m]]); g = h_ if not (h_ == g).all() else g
        gs = {i: np.where((g == i) & (lab == k))[0] for i in np.unique(g[lab == k])}; big = max((ar[q].sum() for q in gs.values()), default=0)
        for q in gs.values():
            if ar[q].sum() > .22 * big: continue
            o = lab[nb_[np.isin(na, q) & ~np.isin(nb_, q)]]; o = o[o != k]
            if len(o): lab[q] = np.bincount(o).argmax(); moved += len(q)
    print(f"LABEL {moved} scraps of hard parts given to their surroundings")
    # a patch called hair in quite another colour isn't hair
    mc = np.stack([np.bincount(P, area * np.clip(z["col"][:, i], 0, 1), nP) for i in range(3)], 1) / np.maximum(ar, 1e-12)[:, None]; sat = lambda c: (c - c.mean(-1, keepdims=True)) / np.maximum(c.mean(-1, keepdims=True), .04)
    for k, p in enumerate(parts):
        h_ = np.where(lab == k)[0]
        if p["kind"] != "hair": continue
        p["style"] = llm.ask_json([llm.img(f"{d}/picture.png"), llm.img(f"{d}/sheet.png"), f"The first picture shows a character, the second the 3D figure made from it, from four sides. Look at the {p['name']} ({p['where']}). Is it \"loose\" (long hair that hangs down freely past the jaw), \"tied\" (braids, a ponytail, a bun, or a long beard) or \"short\" (short, spiky or styled hair, a cap of hair close to the head, or a short beard)? Hair and a beard together count as what the hair on the head is. JSON: {{\"style\": \"loose\" or \"tied\" or \"short\"}}"], check=lambda a: [] if isinstance(a, dict) and a.get("style") in ("loose", "tied", "short") else ["style must be loose, tied or short"], think=False, temperature=0, tag="hair-style")["style"]; print(f"LABEL {p['name']} is {p['style']}")
        if len(h_) < 2: continue
        rgb = llm.ask_json([llm.img(f"{d}/picture.png"), f"What colour is the {p['name']} ({p['where']}; {p['colour']}) in this picture, where it is neither in deep shadow nor in a highlight? JSON: {{\"rgb\": [r, g, b]}} from 0 to 255."], check=lambda a: [] if isinstance(a, dict) and isinstance(a.get("rgb"), list) and len(a["rgb"]) == 3 else ["rgb needs three numbers"], think=False, temperature=0, tag="hair-colour")["rgb"]; m = sat(np.array(rgb, float) / 255); print(f"LABEL {p['name']} is rgb {rgb}")
        for q in h_:
            if np.linalg.norm(sat(mc[q]) - m) < .45: continue
            n_ = nb_[na == q]; n_ = n_[lab[n_] != k]
            if len(n_): w_ = {}; [w_.__setitem__(lab[x], max(w_.get(lab[x], 0), float(np.exp(-6 * np.linalg.norm(mc[x] - mc[q]))))) for x in n_]; lab[q] = max(w_, key=w_.get); print(f"LABEL patch {q} is not the colour of the hair: now {names[lab[q]]}")
    json.dump(ch, open(d + "/character.json", "w"), indent=1); np.savez(d + "/labels.npz", lab=lab[P], patch=lab, raw=raw, names=names, kinds=[p["kind"] for p in parts])
    rng = np.random.default_rng(3); pal = np.array([[.9, .7, .55], [.2, .5, .9], [.9, .2, .2], [.2, .75, .3], [.95, .8, .1], [.6, .3, .8], [.1, .8, .8], [.95, .5, .1], [.5, .5, .5], [.9, .4, .7], [.4, .6, .1], [.3, .3, .6], [.7, .9, .5], [.6, .4, .2], [.2, .2, .2], [1, 1, 1]]); im = Image.new("RGB", (n * 4, n + 24 * ((len(parts) + 3) // 4)), "white"); g = ImageDraw.Draw(im)
    for i, v in enumerate(V): m = G[v] >= 0; q = np.ones((n, n, 3)); q[m] = pal[lab[ids[v][m]] % 16] * (.35 + .65 * A[v].mean(-1)[m][:, None]); im.paste(Image.fromarray((q * 255).astype(np.uint8)), (i * n, 0))
    from look import FONT; from PIL import ImageFont; f = ImageFont.truetype(FONT, 15)
    for i, nme in enumerate(names): x, y = (i % 4) * n + 8, n + 24 * (i // 4); g.rectangle([x, y + 4, x + 16, y + 20], fill=tuple((pal[i % 16] * 255).astype(int)), outline="black"); g.text((x + 22, y + 3), f"{nme} ({parts[i]['kind']})", fill="black", font=f)
    im.save(d + "/labels.png"); sh = [(names[i], round(100 * area[lab[P] == i].sum() / area.sum())) for i in range(len(parts))]; print(f"LABEL {len(seen)} patches, {slow} of them looked at again more slowly, {time.time() - t0:.0f} s; share of the surface in %:", dict(sh))
if __name__ == "__main__": llm.LOG = sys.argv[1] + "/qwen"; run(sys.argv[1], tidy="tidy" in sys.argv)
