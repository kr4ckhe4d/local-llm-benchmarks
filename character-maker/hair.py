"""Hair and beards as separate strands. blender -b --factory-startup --python hair.py -- CHARDIR -> web/hair.bin (none when nothing hangs)
Strands grow from the skin under what was labelled hair, as long as the hair in the figure, and are draped over body and costume."""
import numpy as np, json, math, time, sys, os
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
T0 = time.time(); d = sys.argv[sys.argv.index("--") + 1]; rg = np.random.default_rng(5); fit = np.load(d + "/fit.npz"); Z = np.load(d + "/labels.npz"); pc = np.load(d + "/patches.npz"); L = np.linalg.norm; out_ = d + "/web/hair.bin"; os.makedirs(d + "/web", exist_ok=True)
F, T = fit["F"].astype(float), fit["tri"]; kinds = np.array([str(x) for x in Z["kinds"]]); k = kinds[Z["lab"]]; inner = pc["hidden"][pc["P"]] if "hidden" in pc.files else np.zeros(len(T), bool); names = [str(x) for x in fit["names"]]; J = {n: fit["M"][i, :3, 3] for i, n in enumerate(names)}; up = fit["M"][names.index("Head"), :3, 1]; up = up / L(up); SZ = J["Head"][2] / 1.5; hc = J["Head"] + up * .09 * SZ
def none(m): open(out_, "wb").write(b""); print("HAIR", m); sys.exit()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from tuck import strandy; st_ = np.array([x == "hair" and strandy(p_) for x, p_ in zip(kinds, __import__("json").load(open(d + "/character.json"))["parts"] + [{"name": "skin"}] * len(kinds))]); hair_ = st_[Z["lab"]]; hf = np.where(hair_ & ~inner)[0]
if not len(hf): none("no loose hair in this figure")
C = F[T].mean(1); area = pc["area"]; near = L(C[hf] - hc, axis=1) < .8 * SZ; hf = hf[near]; low = hc[2] - np.percentile(C[hf, 2], 3) if len(hf) else 0
if len(hf) < 300 or low < .16 * SZ: none(f"short hair, kept as it is (reaches {100 * low:.0f} cm below the middle of the head)")
body, quad = fit["body"], fit["quad"]; bt = np.r_[quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]]; HB = BVHTree.FromPolygons(F.tolist(), T[hf].tolist()); dom = np.array(names)[fit["W"].argmax(1)]; hv = np.isin(dom, ("Head", "Neck", "HeadTop_End")) & fit["isb"]; ht = bt[hv[bt].all(1)]
# ---- roots: skin from which the way out meets hair
a = body[ht]; fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); ar = L(fn, axis=1); fn /= np.maximum(ar, 1e-12)[:, None]; fn *= np.sign(((a.mean(1) - hc) * fn).sum(1).mean()); pick = rg.choice(len(ht), 9000, p=ar / ar.sum()); u, v = rg.random((2, 9000)); s = np.sqrt(u); w = np.stack([1 - s, s * (1 - v), s * v], 1); R0 = (a[pick] * w[..., None]).sum(1); N0 = fn[pick]
ok = np.array([(lambda h: h[2] is not None and h[3] < .09 * SZ)(HB.ray_cast(V(p - n * .012), V(n), .1 * SZ)) for p, n in zip(R0, N0)]); print(f"HAIR roots {ok.mean() * 100:.0f}% of the head")
if ok.sum() < 250: none("too little skin under the hair, kept as it is")
R0, N0 = R0[ok], N0[ok]; NS = 3600; i = rg.choice(len(R0), NS, replace=len(R0) < NS); jit = rg.normal(0, .0016, (NS, 3)); roots, dirs = R0[i] + jit, N0[i]
# ---- how long: down to where the figure's own hair ends in that direction
hp = C[hf]; ang = lambda p: np.arctan2(p[..., 0] - hc[0], -(p[..., 1] - hc[1])); ah = ang(hp); ends = []
NG, NP = 140, 10; g = [int(roots[:, 2].argmax())]; q = np.full(NS, 9.)
for _ in range(NG - 1): q = np.minimum(q, ((roots - roots[g[-1]]) ** 2).sum(1)); g.append(int(q.argmax()))
g = np.array(g); LEN = np.zeros(NG)
for n_, r in enumerate(roots[g]):
    da = np.abs((ah - ang(r) + math.pi) % (2 * math.pi) - math.pi); m = da < .5; m = m if m.sum() > 40 else da < 1.1; w_ = hp[m] if m.any() else hp; zlow = np.percentile(w_[:, 2], 5); e = w_[np.abs(w_[:, 2] - zlow) < .04 * SZ]; LEN[n_] = (L((e.mean(0) if len(e) else w_.mean(0)) - r)) * 1.08
LEN = np.clip(LEN, .05, .9 * SZ) * rg.uniform(.82, 1.08, NG); seg = LEN / (NP - 1); print(f"HAIR length {100 * LEN.min():.0f} to {100 * LEN.max():.0f} cm")
# ---- distance grids, negative inside
co = ~inner & ~hair_; allF = np.concatenate([F, body]); allT = np.concatenate([T[co], bt[fit["isb"][bt].all(1)] + len(F)])
def grid(lo, hi, h, plugs=()):
    c = allF[allT]; m = ((c.max(1) > lo - .1) & (c.min(1) < hi + .1)).all(1); b = BVHTree.FromPolygons(allF.tolist(), allT[m].tolist()); n = np.ceil((hi - lo) / h).astype(int) + 1; R = .12; ax = [lo[a] + h * np.arange(n[a]) for a in range(3)]; P = np.stack(np.meshgrid(*ax, indexing="ij"), -1); D = np.array([(lambda q: q[3] if q[0] is not None else R)(b.find_nearest(V(p), R)) for p in P.reshape(-1, 3).tolist()]).reshape(n); ins = np.zeros(n, bool)
    for c_, r in plugs: ins |= (((P - c_) / r) ** 2).sum(-1) < 1
    wall = (D < h * .9) | ins; free = np.zeros(n, bool); free[0] = free[-1] = free[:, 0] = free[:, -1] = True; free &= ~wall & (D > .05)
    for _ in range(400):
        f = free.copy(); f[1:] |= free[:-1]; f[:-1] |= free[1:]; f[:, 1:] |= free[:, :-1]; f[:, :-1] |= free[:, 1:]; f[:, :, 1:] |= free[:, :, :-1]; f[:, :, :-1] |= free[:, :, 1:]; f &= ~wall
        if (f == free).all(): break
        free = f
    inside = ~free & ~((D < h * .9) & ~ins); nr = (D < h * .9) & ~ins
    def cnt(a): s = np.zeros(n); [s.__iadd__(np.roll(a, q, x)) for x in range(3) for q in (-1, 1)]; return s
    return np.where(inside | (nr & (cnt(inside) > cnt(free))), -D, D), lo, h, n
lowz = min(hc[2] - LEN.max() * .95, J["Spine2"][2]); GT = grid(np.array([hc[0] - .36 * SZ, hc[1] - .30 * SZ, max(lowz, .3)]), np.array([hc[0] + .36 * SZ, hc[1] + .36 * SZ, J["Neck"][2] + .03]), .014 * SZ, [(J["Spine2"] + np.array([0, -.01, .03]), np.array([.10, .06, .12]) * SZ)]); GH = grid(hc - np.array([.2, .2, .2]) * SZ, hc + np.array([.2, .2, .24]) * SZ, .0125 * SZ, [(hc, np.array([.055, .065, .08]) * SZ)]); print("HAIR grids", [int(x[0].size) for x in (GT, GH)], "inside", [int((x[0] < 0).sum()) for x in (GT, GH)], f"{time.time() - T0:.0f} s")
def look(G, p):
    D, lo, h, n = G; q = (p - lo) / h; ok = ((q > 0) & (q < np.array(n) - 1.001)).all(-1); q = np.clip(q, 0, np.array(n) - 1.001); i = q.astype(int); f = q - i; r = 0; gr = np.zeros(p.shape)
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1): w = [(f[..., x] if y else 1 - f[..., x]) for x, y in ((0, a), (1, b), (2, c))]; v = D[i[..., 0] + a, i[..., 1] + b, i[..., 2] + c]; r = r + w[0] * w[1] * w[2] * v; gr += np.stack([(1 if a else -1) * w[1] * w[2] * v, (1 if b else -1) * w[0] * w[2] * v, (1 if c else -1) * w[0] * w[1] * v], -1)
    return np.where(ok, r, 1.), gr / np.maximum(L(gr, axis=-1, keepdims=True), 1e-9)
# ---- drape the guides: weight, a little lift off the head, contact, and a pull towards the volume the figure's hair fills
t = np.linspace(0, 1, NP); D0 = dirs[g]; X = roots[g][:, None] + D0[:, None] * (.05 * np.sin(t * 1.4))[None, :, None] + np.array([0, 0, -1]) * (LEN[:, None] * t)[..., None]; X0 = roots[g].copy(); X[:, 0] = X0; vel = np.zeros_like(X); hi = np.clip((X0[:, 2] - hc[2]) / (.1 * SZ), 0, 1); lay = .006 + .024 * hi[:, None] * np.clip(t * 3, 0, 1)[None]; h = 1 / 120; flat = D0 * [1, 1, 0]; ph = rg.uniform(0, 6.3, NG); side = np.stack([np.cos(ph), np.sin(ph), 0 * ph], 1); IT = 1300
for it in range(IT):
    f = np.array([0, 0, -9.8]) + flat[:, None] * (3.4 * (1 - t)[None, :, None] + 1.2) + side[:, None] * .9; old = X.copy(); vel = (vel + f * h) * (.965 if it < 800 else .92); X = X + vel * h
    if it % 20 == 0: near_ = [HB.find_nearest(V(p)) for p in X.reshape(-1, 3).tolist()]; tg = np.array([q[0] for q in near_]).reshape(X.shape); dist = np.array([q[3] for q in near_]).reshape(X.shape[:2])
    X += (tg - X) * (np.clip(dist / .03 - .3, 0, 1) * .03 * np.clip(t * 3, 0, 1))[..., None]
    for _ in range(3):
        for G, ly in ((GT, lay), (GH, lay * .75)): dd, n = look(G, X); m = np.maximum(ly - dd, 0); m[:, 0] = 0; X += n * np.minimum(m, .02)[..., None]
        X[:, 0] = X0
        for i in range(1, NP): e = X[:, i] - X[:, i - 1]; X[:, i] = X[:, i - 1] + e * (seg / np.maximum(L(e, axis=1), 1e-9))[:, None]
    vel = (X - old) / h
d1, _ = look(GT, X[:, 1:]); d2, _ = look(GH, X[:, 1:]); print(f"HAIR settled at {np.abs(vel).max():.2f} m/s, deepest in the body {1000 * d1.min():.0f} mm, in the head {1000 * d2.min():.0f} mm")
K = 3; gi = np.zeros((NS, K), int); gw = np.zeros((NS, K)); off = np.zeros((NS, 3)); rgd = roots[g]
for s in range(NS): dd = ((rgd - roots[s]) ** 2).sum(1); o = np.argsort(dd)[:5]; a = o[0]; okk = [a] + [b for b in o[1:] if L(X[a] - X[b], axis=1).max() < .085][:K - 1]; w = np.array([1 / (np.sqrt(dd[b]) + .004) for b in okk]); w /= w.sum(); gi[s] = okk + [a] * (K - len(okk)); gw[s, :len(w)] = w; off[s] = roots[s] - (X[okk, 0] * w[:, None]).sum(0)
yu = lambda p: np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1).astype(np.float32); parts = [("guide", yu(X)), ("strandG", gi.astype(np.float32)), ("strandW", gw.astype(np.float32)), ("strandO", yu(off)), ("torso", np.clip(np.round(GT[0] * 1000), -127, 127).astype(np.int8)), ("head", np.clip(np.round(GH[0] * 1000), -127, 127).astype(np.int8))]
c = np.average(np.clip(pc["col"][hf], 0, 1), axis=0, weights=area[hf]) ** 2.2 * 1.5; M = dict(ng=NG, np=NP, ns=NS, tint=[round(float(x), 4) for x in np.maximum(c, .004)], grids={n: dict(lo=G[1].tolist(), h=float(G[2]), n=[int(x) for x in G[3]]) for n, G in (("torso", GT), ("head", GH))}, parts={}); o = 0; B = b""
for n, a in parts: b = a.tobytes(); b += b"\0" * (-len(b) % 4); M["parts"][n] = [o, int(a.size), "i1" if a.dtype == np.int8 else "f4"]; B += b; o += len(b)
j = json.dumps(M).encode(); j += b" " * (-len(j) % 4); open(out_, "wb").write(np.uint32(len(j)).tobytes() + j + B); print(f"HAIR wrote {len(B) // 1024} KB, colour {M['tint']}, {time.time() - T0:.0f} s")
