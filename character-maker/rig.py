"""Ties the figure's surface to the skeleton, hangs loose cloth and hair on a net of points, makes the idle loop and writes the web model.
blender -b --factory-startup --python rig.py -- CHARDIR   ->  web/raw.glb, web/cloth.json, web/character.json"""
import numpy as np, json, sys, os, time, struct, math, heapq
from mathutils import Matrix, Vector as V
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
T0 = time.time(); d = sys.argv[sys.argv.index("--") + 1]; os.makedirs(d + "/web", exist_ok=True); fit = np.load(d + "/fit.npz"); Z = np.load(d + "/labels.npz"); ch = json.load(open(d + "/character.json")); parts = ch["parts"]; lab = Z["lab"]; kinds = [str(x) for x in Z["kinds"]]; F, T = fit["F"].astype(float), fit["tri"]; L = np.linalg.norm
# ---- the figure's own file: positions, normals, texture places, pictures
raw = open(d + "/figure.glb", "rb").read(); jl = struct.unpack("<I", raw[12:16])[0]; G = json.loads(raw[20:20 + jl]); BIN = raw[28 + jl:]
def acc(i): a = G["accessors"][i]; v = G["bufferViews"][a["bufferView"]]; c = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]; t = {5126: "f4", 5125: "u4", 5123: "u2", 5121: "u1"}[a["componentType"]]; s = v.get("byteStride", 0); o = v.get("byteOffset", 0) + a.get("byteOffset", 0); z = np.dtype(t).itemsize * c; return (np.frombuffer(BIN, t, a["count"] * c, o).reshape(-1, c) if s in (0, z) else np.stack([np.frombuffer(BIN, t, c, o + k * s) for k in range(a["count"])])).copy()
pr = G["meshes"][0]["primitives"][0]; gpos = acc(pr["attributes"]["POSITION"]); uv = acc(pr["attributes"]["TEXCOORD_0"]).astype(np.float32); gi = acc(pr["indices"]).reshape(-1, 3).astype(int); zg = np.stack([gpos[:, 0], -gpos[:, 2], gpos[:, 1]], 1).astype(float); q_ = np.linalg.lstsq(np.c_[zg, np.ones(len(zg))], F, rcond=None)[0] if len(gpos) == len(F) else None; assert q_ is not None and np.abs(np.c_[zg, np.ones(len(zg))] @ q_ - F).max() < 1e-3, "the figure's points came in another order"; gi = T.astype(int)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from tuck import tuck, strandy; import kit
new = []   # costume pieces that won: they ride on their bone, the old surface is pressed in under them
if os.path.exists(d + "/costume.json"):
    for c in json.load(open(d + "/costume.json")):
        if c["result"] == "new one kept": z = dict(np.load(f"{d}/pieces/{c['piece']}/surf.npz")); new.append((c, z, dict(np.load(f"{d}/pieces/{c['piece']}/v{c['version']}.npz"))))
F0 = F.copy()
yup = lambda p: np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1); C4 = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1.]])
_, wid = np.unique(np.round(F * 2e4).astype(np.int64), axis=0, return_inverse=True); wid = wid.ravel(); nw = wid.max() + 1; P = np.zeros((nw, 3)); P[wid] = F; TW = wid[T]; fn = np.cross(P[TW[:, 1]] - P[TW[:, 0]], P[TW[:, 2]] - P[TW[:, 0]]); VN = np.zeros((nw, 3)); [np.add.at(VN, TW[:, c], fn) for c in range(3)]; VN /= np.maximum(L(VN, axis=1), 1e-12)[:, None]
E = np.unique(np.sort(np.concatenate([TW[:, [0, 1]], TW[:, [1, 2]], TW[:, [2, 0]]]), 1), axis=0); E = E[E[:, 0] != E[:, 1]]; deg = np.maximum(np.bincount(E.ravel(), minlength=nw), 1)
def spread(W, n, keep=None):
    for _ in range(n):
        S = np.stack([np.bincount(E[:, 0], W[E[:, 1], c], nw) + np.bincount(E[:, 1], W[E[:, 0], c], nw) for c in range(W.shape[1])], 1) / deg[:, None]; S = .5 * W + .5 * S; W = S if keep is None else np.where(keep[:, None], W, S)
    return W
# ---- what every point is: the label most of its faces carry
PZ = np.load(d + "/patches.npz"); inner = PZ["hidden"][PZ["P"]]; seenp = np.zeros(len(PZ["hidden"]), bool); [seenp.__setitem__(np.unique(PZ["P"][PZ["face_" + v][PZ["face_" + v] >= 0]]), True) for v in ("front", "back", "left", "right")]; outer = ~inner
cnt = np.zeros((nw, len(parts))); [np.add.at(cnt, (TW[:, c], lab), np.where(inner, .01, 1)) for c in range(3)]; vl = cnt.argmax(1); mixed = (cnt > 0).sum(1) > 1; vk = np.array(kinds)[vl]
# ---- bones: the fitted pose is the rest pose
BN = ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head"] + [s + x for s in ("Left", "Right") for x in ("Shoulder", "Arm", "ForeArm", "Hand", "UpLeg", "Leg", "Foot", "ToeBase")]; names = [str(x) for x in fit["names"]]; fp = fit["par"]; M0 = fit["M"]; bi = {n: i for i, n in enumerate(BN)}; fold = np.zeros(len(names), int)
for i, n in enumerate(names):
    q = i
    while names[q] not in bi: q = fp[q]
    fold[i] = bi[names[q]]
par = [-1 if n == "Hips" else fold[fp[names.index(n)]] for n in BN]; W0 = np.zeros((len(fit["W"]), len(BN))); [W0.__setitem__((slice(None), fold[i]), W0[:, fold[i]] + fit["W"][:, i]) for i in range(len(names))]
B = np.array([M0[names.index(n)] for n in BN]); B[:, :3, :3] /= L(B[:, :3, :3], axis=1, keepdims=True); J = {n: B[i, :3, 3] for n, i in bi.items()}; tipz = {n: B[i, :3, 1] for n, i in bi.items()}
body = fit["body"]; bs = np.where(fit["isb"])[0]; kd = KDTree(len(bs)); [kd.insert(body[i], k) for k, i in enumerate(bs)]; kd.balance(); K = 10; quad = fit["quad"]; bb = BVHTree.FromPolygons(body.tolist(), np.r_[quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]].tolist())
W = np.zeros((nw, len(BN))); db = np.zeros(nw)
for i, p in enumerate(P.tolist()): r = kd.find_n(p, K); dd = np.array([q[2] for q in r]); w = np.exp(-(dd - dd[0]) / .012); W[i] = (W0[bs[[q[1] for q in r]]] * w[:, None]).sum(0) / w.sum(); db[i] = dd[0]
print(f"RIG weights {time.time() - T0:.0f} s"); hand = {"left": "LeftHand", "right": "RightHand", "both": "RightHand"}
soft = np.isin(vk, ("cloth", "tight", "hair")); W = spread(W, 12, ~soft); W = spread(W, 4)
def comps(mask):   # islands among the chosen points
    q = np.arange(nw); e = E[mask[E[:, 0]] & mask[E[:, 1]] & (vl[E[:, 0]] == vl[E[:, 1]])]
    for _ in range(4000):
        n = q.copy(); np.minimum.at(n, e[:, 0], q[e[:, 1]]); np.minimum.at(n, e[:, 1], q[e[:, 0]]); n = n[n]
        if (n == q).all(): break
        q = n
    return q
hard = vk == "hard"; cp_ = comps(hard); u, inv = np.unique(cp_[hard], return_inverse=True); mw = np.stack([np.bincount(inv, W[hard][:, c]) for c in range(len(BN))], 1) / np.bincount(inv)[:, None]; mw = np.where(mw >= np.sort(mw, 1)[:, -2:-1], mw, 0); W[hard] = (mw / mw.sum(1, keepdims=True))[inv]; W = spread(W, 3, hard & ~mixed)
both = False
for k, p in enumerate(parts):
    if p["kind"] == "held": m = vl == k; both |= p.get("hand") == "both"; W[m] = 0; W[m, bi[hand[p.get("hand") or "right"]]] = 1
# no leg moves anything above the hips
leg_ = np.array([any(q in n for q in ("UpLeg", "Leg", "Foot", "Toe")) for n in BN]); hi_ = P[:, 2] > J["Hips"][2] + .08 * (J["Head"][2] / 1.5); print(f"RIG leg weights above the hips taken off {int((hi_ & (W[:, leg_].sum(1) > .02)).sum())} points"); W[np.ix_(hi_, leg_)] = 0; z_ = W.sum(1) < 1e-6; W[z_, BN.index("Spine1")] = 1; W /= W.sum(1, keepdims=True)
# ---- loose cloth: how far along the surface every point lies from where the cloth is fixed
STR = os.path.exists(d + "/web/hair.bin") and os.path.getsize(d + "/web/hair.bin") > 0; SZ = J["Head"][2] / 1.5; zc = {"head": J["Head"][2] - .01, "shoulders": J["LeftArm"][2] - .03, "chest": J["Spine2"][2], "waist": J["Spine"][2] + .01, "hips": J["Hips"][2] - .05, "arms": J["LeftForeArm"][2]}; free = np.zeros(nw, bool); g = np.full(nw, np.inf); stiff = np.ones(nw)
for k, p in enumerate(parts):
    m = vl == k
    if p["kind"] == "cloth": z0 = zc[p.get("hangs_from", "waist")]; free |= m & (P[:, 2] < z0) ; up = (VN[:, 2] > .45) & (db < .05) & (P[:, 2] > J["Spine2"][2]); free &= ~(m & up)
    if p["kind"] == "hair" and not (STR and strandy(p)) and p.get("style") != "short": free |= m & (L(P - (J["Head"] + tipz["Head"] * .09 * SZ), axis=1) > .135 * SZ); stiff[m] = 1.5
guess = np.zeros(nw, bool); guess[TW[~inner & ~seenp[PZ["P"]]]] = True; known = np.zeros(nw, bool); known[TW[~inner & seenp[PZ["P"]]]] = True; free &= known | (vk == 'cloth')   # hair swings only where it was really looked at; the back of a cloth swings with its front
touch = np.zeros(nw, bool); a, b = free[E[:, 0]], free[E[:, 1]]; touch[E[a & ~b, 0]] = True; touch[E[b & ~a, 1]] = True
# a border with skin or other things low down is a hem that rests against something, not a seam: it is cut, not held
top = np.full(nw, -9.); [top.__setitem__(vl == k, zc[p.get("hangs_from", "waist")] - .10 * SZ) for k, p in enumerate(parts) if p["kind"] == "cloth"]; hm = vk == "hair"; top[hm] = -9
other = ~np.isin(vk, ("cloth", "hair")); near_other = np.zeros(nw, bool); near_other[E[other[E[:, 1]], 0]] = True; near_other[E[other[E[:, 0]], 1]] = True; near_same = np.zeros(nw, bool); fixedcloth = ~free & ~other; near_same[E[fixedcloth[E[:, 1]], 0]] = True; near_same[E[fixedcloth[E[:, 0]], 1]] = True; hardv = vk == "hard"; near_hard = np.zeros(nw, bool); near_hard[E[hardv[E[:, 1]], 0]] = True; near_hard[E[hardv[E[:, 0]], 1]] = True; grip_z = np.full(nw, -9.)   # a belt or bag across the upper part of a cloth holds it; what it brushes lower down doesn't
for k, p in enumerate(parts):
    if p["kind"] == "cloth" and (vl == k).any(): z0 = zc[p.get("hangs_from", "waist")]; grip_z[vl == k] = z0 - (.2 if p.get('hangs_from') in ('head', 'shoulders', 'chest') else .42) * max(z0 - np.percentile(P[vl == k, 2], 2), .1)
start = touch & ((near_same & (P[:, 2] > grip_z)) | (near_hard & (P[:, 2] > grip_z)) | (P[:, 2] > top)); g[start] = 0; nb = [[] for _ in range(nw)]; ln = L(P[E[:, 0]] - P[E[:, 1]], axis=1); both_f = free[E[:, 0]] & free[E[:, 1]]
for (i, j), l in zip(E[both_f].tolist(), ln[both_f].tolist()): nb[i].append((j, l)); nb[j].append((i, l))
h = [(0., i) for i in np.where(start)[0].tolist()]; heapq.heapify(h); gl = g.tolist()
while h:
    x, i = heapq.heappop(h)
    if x > gl[i]: continue
    for j, l in nb[i]:
        if x + l < gl[j]: gl[j] = x + l; heapq.heappush(h, (x + l, j))
g = np.array(gl)
for _ in range(12):   # tufts and ribbons that don't touch what hangs are sewn to the nearest bit of the same part that does
    lost = free & ~np.isfinite(g); src = np.where(free & np.isfinite(g))[0]; li = np.where(lost)[0]
    if not len(li) or not len(src): break
    new_ = 0
    for k in np.unique(vl[li]):
        s_ = src[vl[src] == k]; kt = KDTree(len(s_)); [kt.insert(P[i], n_) for n_, i in enumerate(s_)]; kt.balance()
        for i in li[vl[li] == k] if len(s_) else []:
            _, n_, d_ = kt.find(P[i])
            if d_ < .06 * SZ: g[i] = g[s_[n_]] + d_; new_ += 1
    if not new_: break
lost = free & ~np.isfinite(g); free &= ~lost
def groups(mask):
    q = np.arange(nw); e = E[mask[E[:, 0]] & mask[E[:, 1]]]
    for _ in range(4000):
        n = q.copy(); np.minimum.at(n, e[:, 0], q[e[:, 1]]); np.minimum.at(n, e[:, 1], q[e[:, 0]]); n = n[n]
        if (n == q).all(): break
        q = n
    return q
# a scrap that doesn't reach up to where such cloth hangs from is a wrong label or something wrapped: it moves with the body
cm = np.isin(vk, ("cloth",)); gq = groups(cm); zt = np.full(nw, -9.); np.maximum.at(zt, gq[cm], P[cm, 2]); low = cm & (zt[gq] < np.where(cm, top, 9) - .12 * SZ); print(f"RIG scraps held {int((low & free).sum())}"); free &= ~low
hh = vk == "hair"; gq = groups(hh); nearh = np.full(nw, 9.); np.minimum.at(nearh, gq[hh], L(P[hh] - J["Head"], axis=1)); far = hh & (nearh[gq] > .22 * SZ); print(f"RIG hair scraps held {int((far & free).sum())}"); free &= ~far
g[~free] = 0; print(f"RIG loose points {free.sum()} of {nw}, islands without a seam {lost.sum()}, longest hang {g.max():.2f} m, {time.time() - T0:.0f} s")
# ---- control points, spread evenly over the loose cloth and its seam
have = free.sum() > 200; rng = np.random.default_rng(1)
if not have: free[:] = False; g[:] = 0   # nothing hangs, or only specks: the figure has no swinging cloth
if have:
    cand = np.where(free)[0]; cand = cand[rng.permutation(len(cand))][:30000]; seam = start[cand]; cand = np.r_[cand[seam], cand[~seam]]; r = .045 * SZ
    while True:
        S_ = []; kp = np.zeros((0, 3))
        for i in cand:
            if len(S_) == 0 or ((kp - P[i]) ** 2).sum(1).min() > r * r: S_.append(i); kp = P[S_]
            if len(S_) > 230: break
        if len(S_) <= 230: break
        r *= 1.12
    S_ = np.array(S_); nc = len(S_); cg = g[S_].copy(); fixed = cg < .5 * r; kd = KDTree(nc); [kd.insert(P[i], k) for k, i in enumerate(S_)]; kd.balance(); fv = np.where(free)[0]; NN = np.array([[q[1] for q in kd.find_n(P[i], min(6, nc))] for i in fv]); ND = np.array([[q[2] for q in kd.find_n(P[i], min(6, nc))] for i in fv])
    # neighbours: two control points that share surface between them
    pa = np.sort(NN[:, :2], 1); u, c = np.unique(pa[:, 0] * nc + pa[:, 1], return_counts=True); u = u[c > 6]; LK = {(int(q // nc), int(q % nc)) for q in u}; nbr = [set() for _ in range(nc)]; [(nbr[a].add(b), nbr[b].add(a)) for a, b in LK]
    Cw = np.exp(-(ND / (.75 * r)) ** 2)
    for q in range(1, NN.shape[1]): Cw[:, q] *= [NN[i, q] in nbr[NN[i, 0]] for i in range(len(fv))]
    Cw /= Cw.sum(1, keepdims=True); hp = [(0., i, -1) for i in np.where(fixed)[0].tolist()]; heapq.heapify(hp); up = np.full(nc, -2); cd = np.full(nc, np.inf)
    while hp:
        x, i, p = heapq.heappop(hp)
        if up[i] > -2: continue
        up[i] = p; cd[i] = x; [heapq.heappush(hp, (x + float(L(P[S_[i]] - P[S_[j]])), j, i)) for j in nbr[i] if up[j] == -2]
    for _ in range(nc):   # pieces of the net that reach no seam are tied to the nearest piece of the same part that does
        un = np.where(up == -2)[0]; ok = np.where(up > -2)[0]
        if not len(un) or not len(ok): break
        D_ = L(P[S_[un]][:, None] - P[S_[ok]][None], axis=2) + 9. * (vl[S_[un]][:, None] != vl[S_[ok]][None]); i, j = np.unravel_index(D_.argmin(), D_.shape)
        if D_[i, j] > 9: break
        a_, b_ = int(un[i]), int(ok[j]); LK.add((min(a_, b_), max(a_, b_))); nbr[a_].add(b_); nbr[b_].add(a_); hp = [(float(cd[b_] + D_[i, j]), a_, b_)]
        while hp:
            x, q_, p_ = heapq.heappop(hp)
            if up[q_] > -2: continue
            up[q_] = p_; cd[q_] = x; [heapq.heappush(hp, (x + float(L(P[S_[q_]] - P[S_[w_]])), w_, q_)) for w_ in nbr[q_] if up[w_] == -2]
    fixed |= up == -2; up[up == -2] = -1; cd[~np.isfinite(cd)] = 0; rt = np.where(up == -1, np.arange(nc), up)
    for _ in range(60): rt = np.where(up[rt] == -1, rt, rt[rt])
    boneof = W[S_].argmax(1); print(f"RIG net {nc} points, {fixed.sum()} fixed, {len(LK)} links, spacing {100 * r:.1f} cm, {time.time() - T0:.0f} s")
else: nc = 0; S_ = np.zeros(0, int); fv = np.zeros(0, int)
# ---- four influences for every point, net and bones together
nj = len(BN) + nc; top4 = np.argsort(-W, 1)[:, :4]; w4 = np.take_along_axis(W, top4, 1); w4 /= np.maximum(w4.sum(1, keepdims=True), 1e-9); JI = {"rest": (top4, w4)}
if nc:
    q = np.argsort(-Cw, 1)[:, :4]; ci, cw = np.take_along_axis(NN, q, 1) + len(BN), np.take_along_axis(Cw, q, 1); cw /= cw.sum(1, keepdims=True); f = np.clip(g[fv] / (.9 * r), 0, 1); f = f * f * (3 - 2 * f); mi = f < .999; a = np.c_[ci[:, :2], top4[fv][:, :2]]; aw = np.c_[cw[:, :2] / cw[:, :2].sum(1, keepdims=True) * f[:, None], w4[fv][:, :2] / w4[fv][:, :2].sum(1, keepdims=True) * (1 - f[:, None])]; ci[mi], cw[mi] = a[mi], aw[mi]; ti, tw = top4.copy(), w4.copy(); ti[fv], tw[fv] = ci, cw; JI["cloth"] = (ti, tw)
mix = free[TW].any(1) & (~free[TW] & ~np.isin(vk, ('cloth', 'hair'))[TW]).any(1) & (np.where(free[TW], g[TW], 0).max(1) > .04 * SZ); outer &= ~mix; print(f'RIG cut {int(mix.sum())} faces between what swings and what it only touches'); loose = free[TW].any(1); nonfree_part = np.isin(np.array(kinds)[lab], ("cloth", "hair")); loose &= nonfree_part & outer
if STR:   # strands take the place of the solid hair: a thin coat of it stays on the skin, the rest goes
    hl = np.array([q["kind"] == "hair" and strandy(q) for q in parts])[lab]; i = np.unique(T[hl & outer]); q = [bb.find_nearest(p) for p in F[i].tolist()]; gone = np.zeros(len(F), bool); gone[i] = [x[3] > .05 * SZ for x in q]; cen = J["Head"] + tipz["Head"] * .07 * SZ; F[i] = [np.array(x[0]) + (np.array(x[0]) - cen) / L(np.array(x[0]) - cen) * .002 for x in q]; outer &= ~(hl & gone[T].any(1)); P[wid] = F; loose &= ~hl
hf = np.isin(np.array(kinds)[lab], ("hard", "held")) & ~loose & outer; meshes = {"Figure": ~loose & ~hf & outer, "Hard": hf, "Cloth": loose}   # only hard things may shine like metal
# ---- legs and arms inside the clothes, pulled under the figure's surface, in the colour of what covers them
SG = 1 if np.einsum("ij,ij->i", F[T[:, 0]], np.cross(F[T[:, 1]], F[T[:, 2]])).sum() > 0 else -1; bm = np.isin(np.array(BN)[W0.argmax(1)], [s + x for s in ("Left", "Right") for x in ("UpLeg", "Leg", "Arm", "ForeArm")]) & fit["isb"]; lq = quad[bm[quad].all(1)]; use, lq = np.unique(lq, return_inverse=True); lq = lq.reshape(-1, 4); ip = body[use].copy()
ub = np.array(BN)[W0[use].argmax(1)]
for s_ in ("Left", "Right"):   # thinner than the real limb, so it never shows through the skin: only through gaps
    for x, y in (("UpLeg", "Leg"), ("Leg", "Foot"), ("Arm", "ForeArm"), ("ForeArm", "Hand")): m = ub == s_ + x; o_, ax_ = J[s_ + x], J[s_ + y] - J[s_ + x]; t = ((ip[m] - o_) @ ax_) / (ax_ @ ax_); c = o_ + t[:, None] * ax_; ip[m] = c + (ip[m] - c) * .62
pc = np.load(d + "/patches.npz"); tone = lambda m: np.median(pc["col"][m], 0) if m.any() else np.array([.05, .04, .03]); tk = np.isin(np.array(kinds)[lab], ("tight", "skin")); incol = tone(tk) * .75
# ---- idle loop: feet stay planted (two-bone IK), a hand on a shared grip stays there
X_, Y_, Z_ = (1, 0, 0), (0, 1, 0), (0, 0, 1); rot = lambda ax, dg: np.array(Matrix.Rotation(math.radians(dg), 4, V(ax))); rel = [np.linalg.inv(B[par[i]]) @ B[i] if par[i] >= 0 else B[i] for i in range(len(BN))]
def fk(D, ht=(0, 0, 0)):
    Q = []
    for i, n in enumerate(BN):
        m = (Q[par[i]] if par[i] >= 0 else np.eye(4)) @ rel[i]
        if n == "Hips": m = m.copy(); m[:3, 3] += ht
        if n in D: h_ = m[:3, 3].copy(); m = D[n] @ m; m[:3, 3] = h_
        Q.append(m)
    return Q
bet = lambda a, b: np.array(V(a).rotation_difference(V(b)).to_matrix())
def ik(D, ht, chain):
    D = dict(D)
    for U, Lo, En, tg in chain:
        Q = fk(D, ht); t4 = tg(Q); a, b, c = (Q[bi[n]][:3, 3].copy() for n in (U, Lo, En)); t = t4[:3, 3]; l1, l2 = L(b - a), L(c - b); D_ = min(L(t - a), (l1 + l2) * .9995); want = math.acos(np.clip((l1 * l1 + l2 * l2 - D_ * D_) / (2 * l1 * l2), -1, 1)); u, v = a - b, c - b; hv = math.acos(np.clip(u @ v / (l1 * l2), -1, 1)); n = np.cross(u, v); n = n / L(n) if L(n) > 1e-4 * l1 * l2 else B[bi[Lo]][:3, 0]; Rl = rot(n, math.degrees(want - hv))[:3, :3]; c2 = b + Rl @ v; Ru = bet(c2 - a, t - a)
        for nm, R in ((U, Ru @ Q[bi[U]][:3, :3]), (Lo, Ru @ Rl @ Q[bi[Lo]][:3, :3]), (En, t4[:3, :3])): q = fk({k: v for k, v in D.items() if k != nm}, ht)[bi[nm]][:3, :3]; X = np.eye(4); X[:3, :3] = R @ np.linalg.inv(q); D[nm] = X
    return D
Q0 = fk({}); grip = np.linalg.inv(Q0[bi["RightHand"]]) @ Q0[bi["LeftHand"]]; N, STEP, FPS = 240, 6, 30; frames = list(range(0, N + 1, STEP)); keys = np.zeros((len(frames), len(BN), 4, 4)); drift = []
for k, f_ in enumerate(frames):
    tt = (f_ % N) / N; s = lambda f, ph=0.: math.sin(2 * math.pi * (f * tt + ph)); br = s(2, -.04) + .18 * s(4, .1); sw = s(1); lk = math.tanh(1.9 * s(1, .12)) / math.tanh(1.9); nod = s(1, .35) + .4 * s(2, .2); ht = np.array([.0085 * sw, .002 * s(2, .2), -.0035 + .0030 * br - .0025 * s(2, .25)])
    D = {"Hips": rot(Y_, -.55 * sw) @ rot(Z_, 1.0 * s(1, .08)), "Spine": rot(Y_, .45 * sw) @ rot(X_, .45 * br), "Spine1": rot(X_, .75 * br) @ rot(Z_, -.5 * s(1, .08)), "Spine2": rot(X_, .6 * br) @ rot(Y_, .5 * sw), "LeftShoulder": rot(Y_, -1.3 * br), "RightShoulder": rot(Y_, 1.3 * br), "Neck": rot(X_, -.9 * br - .5 * nod) @ rot(Z_, 2.0 * lk), "Head": rot(X_, -.8 * br - 1.0 * nod) @ rot(Z_, 4.0 * lk) @ rot(Y_, -1.3 * s(1, .30)), "RightArm": rot(X_, 1.3 * s(1, .55)), "RightForeArm": rot(X_, 1.0 * s(2, .1)) @ rot(Z_, 1.0 * s(1, .62)), "RightHand": rot(Y_, 1.3 * s(1, .7))}
    ch_ = [(s_ + "UpLeg", s_ + "Leg", s_ + "Foot", lambda Q, s_=s_: Q0[bi[s_ + "Foot"]]) for s_ in ("Left", "Right")]
    if both: ch_.append(("LeftArm", "LeftForeArm", "LeftHand", lambda Q: Q[bi["RightHand"]] @ grip))
    else: D.update(LeftArm=rot(X_, 1.2 * s(1, .2)), LeftForeArm=rot(X_, 1.0 * s(2, .35)))
    Q = fk(ik(D, ht, ch_), ht); drift.append(max(L(Q[bi[s_ + "Foot"]][:3, 3] - Q0[bi[s_ + "Foot"]][:3, 3]) for s_ in ("Left", "Right"))); keys[k] = Q
print(f"RIG feet drift {1000 * max(drift):.2f} mm, left hand held {both}")
# ---- the file
out = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0])], nodes=[], meshes=[], accessors=[], bufferViews=[], materials=[], textures=[], images=[], samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)], skins=[], animations=[], extensionsUsed=[]); blob = bytearray()
def put(b, **k): blob.extend(b"\0" * (-len(blob) % 4)); out["bufferViews"].append(dict(buffer=0, byteOffset=len(blob), byteLength=len(b), **k)); blob.extend(b); return len(out["bufferViews"]) - 1
def A(a, ty, norm=False): a = np.ascontiguousarray(a); ct = {"f4": 5126, "u4": 5125, "u2": 5123, "u1": 5121}[a.dtype.str[1:]]; x = dict(bufferView=put(a.tobytes()), componentType=ct, count=len(a), type=ty); (x.update(min=a.reshape(len(a), -1).min(0).tolist(), max=a.reshape(len(a), -1).max(0).tolist()) if a.dtype.kind == "f" and ty in ("VEC3", "SCALAR") else 0); out["accessors"].append(x); return len(out["accessors"]) - 1
im = []
painted = d + "/web/base.png"; bt = G["textures"][G["materials"][pr["material"]]["pbrMetallicRoughness"]["baseColorTexture"]["index"]]; base_i = bt.get("source", bt.get("extensions", {}).get("EXT_texture_webp", {}).get("source"))
for n_, i in enumerate(G["images"]):
    if n_ == base_i and os.path.exists(painted): out["images"].append(dict(name="painted", mimeType="image/png", bufferView=put(open(painted, "rb").read()))); print("RIG the painted colours are used"); continue   # paint.py
    v = G["bufferViews"][i["bufferView"]]; o = v.get("byteOffset", 0); out["images"].append(dict(name=f"map{n_}", mimeType=i["mimeType"], bufferView=put(BIN[o:o + v["byteLength"]])))
out["textures"] = [{**t, "sampler": 0} for t in G["textures"]]; out["extensionsUsed"] = [e for e in G.get("extensionsUsed", []) if e == "EXT_texture_webp"]; mt = json.loads(json.dumps(G["materials"][0])); mt["doubleSided"] = True; mt["name"] = "Figure"; mh = json.loads(json.dumps(mt)); mh["name"] = "Hard"; mt["pbrMetallicRoughness"]["metallicFactor"] = 0; out["materials"] = [mt, dict(name="Inside", pbrMetallicRoughness=dict(baseColorFactor=[*[float(x) for x in np.clip(incol, 0, 1) ** 2.2], 1], metallicFactor=0, roughnessFactor=.9)), mh]
fnv = np.cross(F[T[:, 1]] - F[T[:, 0]], F[T[:, 2]] - F[T[:, 0]]) * SG; nrm = VN[wid] * SG if "NORMAL" not in pr["attributes"] else None
if nrm is None: n0 = acc(pr["attributes"]["NORMAL"]).astype(float); q = (yup(VN[wid]) * n0).sum(1).mean(); nrm = None; gn = n0 if abs(q) > .5 else yup(VN[wid])
else: gn = yup(nrm)
nodes = out["nodes"]; nodes.append(dict(name="Character", children=[])); jn = []; CB = C4 @ B
def trs(m): l, q, s = Matrix(m).decompose(); return list(l), [q.x, q.y, q.z, q.w]
for i, n in enumerate(BN): l, q = trs(np.linalg.inv(CB[par[i]]) @ CB[i] if par[i] >= 0 else CB[i]); nodes.append(dict(name="mixamorig" + n, translation=l, rotation=q, children=[])); jn.append(len(nodes) - 1); nodes[jn[par[i]] if par[i] >= 0 else 0]["children"].append(jn[i])
for k in range(nc): nodes.append(dict(name=f"C_{k}", translation=yup(P[S_[k]]).tolist())); jn.append(len(nodes) - 1); nodes[0]["children"].append(jn[-1])
IB = [np.linalg.inv(m) for m in CB]
for k in range(nc): m = np.eye(4); m[:3, 3] = -yup(P[S_[k]]); IB.append(m)
out["skins"].append(dict(joints=jn, skeleton=0, inverseBindMatrices=A(np.array(IB).transpose(0, 2, 1).reshape(-1, 16).astype("f4"), "MAT4")))
def mesh(name, pos, nor, tex, ix, ji, jw, mat): jw = np.round(jw * 65535).astype(int); jw[:, 0] += 65535 - jw.sum(1); at = dict(POSITION=A(pos.astype("f4"), "VEC3"), NORMAL=A(nor.astype("f4"), "VEC3"), JOINTS_0=A(ji.astype("u2"), "VEC4"), WEIGHTS_0=A(jw.astype("u2"), "VEC4")); out["accessors"][-1]["normalized"] = True; (at.update(TEXCOORD_0=A(tex.astype("f4"), "VEC2")) if tex is not None else 0); out["meshes"].append(dict(name=name, primitives=[dict(attributes=at, indices=A(ix.astype("u4").ravel(), "SCALAR"), material=mat)])); nodes.append(dict(name=name, mesh=len(out["meshes"]) - 1, skin=0)); nodes[0]["children"].append(len(nodes) - 1)
for c, z, p in new: F = tuck(F, T, z, parts[int(z["part"])]["kind"])
for nm, m in meshes.items():
    if not m.any(): continue
    t = gi[m]; us, ix = np.unique(t, return_inverse=True); ti, tw = JI["cloth" if nm == "Cloth" else "rest"]; s = np.argsort(-tw[wid[us]], 1); mesh(nm, yup(F[us]), gn[us], uv[us], ix.reshape(-1, 3), np.take_along_axis(ti[wid[us]], s, 1), np.take_along_axis(tw[wid[us]], s, 1), 2 if nm == "Hard" else 0)
iv_ = BVHTree.FromPolygons(F0.tolist(), T[~inner].tolist()); i = np.arange(40) + .5; ph_ = np.arccos(1 - 2 * i / 40); th_ = np.pi * (1 + 5 ** .5) * i; DR = [V(q) for q in np.stack([np.cos(th_) * np.sin(ph_), np.sin(th_) * np.sin(ph_), np.cos(ph_)], 1)]; shut = np.array([sum(iv_.ray_cast(V(p), q)[2] is not None for q in DR) >= 37 for p in ip]); lq = lq[shut[lq].all(1)]   # only where the figure really encloses it
tq = np.r_[lq[:, [0, 1, 2]], lq[:, [0, 2, 3]]]; n_ = np.zeros_like(ip); f3 = np.cross(ip[tq[:, 1]] - ip[tq[:, 0]], ip[tq[:, 2]] - ip[tq[:, 0]]); [np.add.at(n_, tq[:, c], f3) for c in range(3)]; n_ /= np.maximum(L(n_, axis=1), 1e-12)[:, None]; t4 = np.argsort(-W0[use], 1)[:, :4]; q4 = np.take_along_axis(W0[use], t4, 1); mesh("Inside", yup(ip), yup(n_), None, tq, t4, q4 / q4.sum(1, keepdims=True), 1)
for c, z, p in new:   # sharp edges stay sharp: points are shared only between faces that meet smoothly
    b = str(z["bone"]); b = b if b in bi else BN[fold[names.index(b)]]; v = z["org"] + p["V"] @ z["rot"].T / 100; t = p["T"]
    for k, mn in enumerate(p["mats"]):
        pr_ = kit.look(str(mn))
        q = t[p["M"] == k]; f = np.cross(v[q[:, 1]] - v[q[:, 0]], v[q[:, 2]] - v[q[:, 0]]); ok_ = L(f, axis=1) > 1e-12; q, f = q[ok_], f[ok_]; fu = f / L(f, axis=1)[:, None]; vn = np.zeros_like(v); [np.add.at(vn, q[:, i], f) for i in range(3)]; vn /= np.maximum(L(vn, axis=1), 1e-15)[:, None]; cn = vn[q]; flat = (cn * fu[:, None]).sum(-1) < .72; cn = np.where(flat[..., None], fu[:, None], cn); pv = v[q].reshape(-1, 3); key = np.round(np.c_[pv * 2e5, cn.reshape(-1, 3) * 60]).astype(np.int64); _, fi, iv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        out["materials"].append(dict(name=str(mn), doubleSided=True, pbrMetallicRoughness=dict(baseColorFactor=[*[float(x) for x in pr_[:3]], 1], metallicFactor=float(pr_[3]), roughnessFactor=float(max(pr_[4], .2))))); ji = np.zeros((len(fi), 4), int); ji[:, 0] = bi[b]; jw = np.zeros((len(fi), 4)); jw[:, 0] = 1; mesh(f"{c['piece']} {mn}", yup(pv[fi]), yup(cn.reshape(-1, 3)[fi]), None, iv.reshape(-1, 3), ji, jw, len(out["materials"]) - 1)
if new: print("RIG new pieces", [(c["piece"], str(z["bone"])) for c, z, p in new])
ta = A(np.array(frames, "f4") / FPS, "SCALAR"); an = dict(name="Idle", samplers=[], channels=[]); CK = C4 @ keys
for i, n in enumerate(BN):
    loc = [trs(np.linalg.inv(CK[k, par[i]]) @ CK[k, i] if par[i] >= 0 else CK[k, i]) for k in range(len(frames))]; q = np.array([x[1] for x in loc]); [q.__setitem__(k, -q[k]) for k in range(1, len(q)) if q[k] @ q[k - 1] < 0]
    for pth, a, ty in (("rotation", q, "VEC4"),) + ((("translation", np.array([x[0] for x in loc]), "VEC3"),) if n == "Hips" else ()): an["samplers"].append(dict(input=ta, output=A(a.astype("f4"), ty), interpolation="LINEAR")); an["channels"].append(dict(sampler=len(an["samplers"]) - 1, target=dict(node=jn[i], path=pth)))
out["animations"].append(an); blob.extend(b"\0" * (-len(blob) % 4)); out["buffers"] = [dict(byteLength=len(blob))]; out = {k: v for k, v in out.items() if v != []}; jb = json.dumps(out).encode(); jb += b" " * (-len(jb) % 4); open(d + "/web/raw.glb", "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(jb) + len(blob)) + struct.pack("<II", len(jb), 0x4E4F534A) + jb + struct.pack("<II", len(blob), 0x004E4942) + blob)
# ---- for the page: the net, the body as capsules, where to look
st_ = np.zeros(nw, bool); st_[TW[outer & ~loose]] = True; st_ &= ~free & np.isin(vk, ('hard', 'tight', 'skin')); still_ = P[st_]; sdom = np.array(BN)[W[st_].argmax(1)]; caps = []; pbody = body[bs]; dom = np.array(BN)[W0[bs].argmax(1)]
for a, b_ in [("Hips", "Spine1"), ("Spine1", "Neck"), ("Neck", "Head")] + [(s + x, s + y) for s in ("Left", "Right") for x, y in (("Arm", "ForeArm"), ("ForeArm", "Hand"), ("UpLeg", "Leg"), ("Leg", "Foot"))]:
    m = np.isin(dom, {"Hips": ["Hips", "Spine"], "Spine1": ["Spine1", "Spine2"]}.get(a, [a])); q = pbody[m]; ab = J[b_] - J[a]; t = np.clip(((q - J[a]) @ ab) / (ab @ ab), 0, 1); bare = float(np.percentile(L(q - J[a] - t[:, None] * ab, axis=1), 35)); q = still_[np.isin(sdom, {"Hips": ["Hips", "Spine"], "Spine1": ["Spine1", "Spine2"]}.get(a, [a]))]; worn = 0.
    if len(q) > 60: t = ((q - J[a]) @ ab) / (ab @ ab); q, t = q[(t > 0) & (t < 1)], t[(t > 0) & (t < 1)]; worn = float(np.percentile(L(q - J[a] - t[:, None] * ab, axis=1), 80)) if len(q) > 60 else 0.
    caps.append([a, b_, round(min(max(bare, worn), 2.2 * bare), 4)])   # as thick as what is worn on it, so the wind can't blow a cloak through a coat
net = dict(points=np.round(yup(P[S_]), 5).tolist(), up=[], bone=[], depth=[], links=[], caps=caps, stiff=[])
# everything that hangs from the same place keeps the same upright, whichever limb it brushes
trunk = [{'head': 'Spine2', 'shoulders': 'Spine2', 'chest': 'Spine2', 'waist': 'Hips', 'hips': 'Hips'}.get(p.get('hangs_from', 'waist')) for p in parts] + [None]
if nc: net.update(up=up.tolist(), bone=[BN[boneof[r_]] if fixed[i] or vk[S_[i]] != 'cloth' or trunk[vl[S_[i]]] is None else trunk[vl[S_[i]]] for i, r_ in enumerate(rt)], depth=np.round(cd, 4).tolist(), links=[list(x) for x in sorted(LK)], stiff=stiff[S_].tolist())
json.dump(net, open(d + "/web/cloth.json", "w")); lo, hi = F.min(0), F.max(0); hc = J["Head"] + tipz["Head"] * .08 * SZ; mid = (lo + hi) / 2; yl = lambda p: np.round(yup(np.asarray(p)), 3).tolist(); wd = float(hi[0] - lo[0]); hg = float(hi[2])
json.dump(dict(name=ch["name"], summary=ch["summary"], views=dict(whole=[yl([mid[0], 0, hg / 2]), -18, 3, wd * 1.04, hg * 1.05], face=[yl(hc), -20, 3, .55 * SZ, .62 * SZ], chest=[yl((J["Spine2"] + J["Neck"]) / 2), 8, 6, .85 * SZ, .7 * SZ], back=[yl([mid[0], 0, hg / 2]), 165, 5, wd * 1.04, hg * 1.05]), cloth=bool(nc), head=np.round(np.array(IB[BN.index("Head")]).T.ravel(), 6).tolist()), open(d + "/web/character.json", "w"), indent=1); print(f"RIG wrote {len(blob) >> 20} MB, faces", {k: int(m.sum()) for k, m in meshes.items()}, f"{time.time() - T0:.0f} s")
