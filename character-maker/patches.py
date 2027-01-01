"""Cuts the figure's surface into patches of one colour and place, and notes which patch every pixel of the four views shows.
blender -b --factory-startup --python patches.py -- CHARDIR"""
import bpy, numpy as np, json, sys, time
from mathutils.bvhtree import BVHTree
from mathutils import Vector
t0 = time.time(); d = sys.argv[sys.argv.index("--") + 1]; fit = np.load(d + "/fit.npz"); F, T, k = fit["F"], fit["tri"], float(fit["k"]); VW = json.load(open(d + "/views.json"))
[bpy.data.objects.remove(o) for o in list(bpy.data.objects)]; bpy.ops.import_scene.gltf(filepath=d + "/figure.glb"); f = next(o for o in bpy.context.selected_objects if o.type == "MESH"); uv = np.empty(len(f.data.loops) * 2); f.data.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 3, 2).mean(1)
mat = f.data.materials[0]; tex = None
for l in mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].links:
    st = [l.from_node]
    while st:
        n = st.pop()
        if n.type == "TEX_IMAGE": tex = n.image; break
        st += [q.from_node for i in n.inputs for q in i.links]
w, h = tex.size; px = np.empty(w * h * 4, np.float32); tex.pixels.foreach_get(px); px = px.reshape(h, w, 4)[:, :, :3]; px = px[:h // 4 * 4, :w // 4 * 4].reshape(h // 4, 4, w // 4, 4, 3).mean((1, 3)); hh, ww = px.shape[:2]; col = px[np.clip((uv[:, 1] % 1 * hh).astype(int), 0, hh - 1), np.clip((uv[:, 0] % 1 * ww).astype(int), 0, ww - 1)]
_, wid = np.unique(np.round(F * 2e4).astype(np.int64), axis=0, return_inverse=True); TW = wid.ravel()[T]; nw = TW.max() + 1; C = F[T].mean(1); N = np.cross(F[T[:, 1]] - F[T[:, 0]], F[T[:, 2]] - F[T[:, 0]]); area = np.linalg.norm(N, axis=1) / 2; cn = np.maximum(np.bincount(TW.ravel(), minlength=nw), 1)
def smooth(x, n):
    for _ in range(n): x = (np.bincount(TW.ravel(), np.repeat(x, 3), nw) / cn)[TW].mean(1)
    return x
cs = np.stack([smooth(col[:, i].astype(float), 5) for i in range(3)], 1); g = np.clip(cs, 0, 1) ** .45; lab = np.stack([g.mean(1), g[:, 0] - g[:, 1], (g[:, 0] + g[:, 1]) / 2 - g[:, 2]], 1) * [1, 2.6, 2.0]
# creases: how deep a point lies between its neighbours; patches grow apart there
VNw = np.zeros((nw, 3)); [np.add.at(VNw, TW[:, c_], N) for c_ in range(3)]; VNw /= np.maximum(np.linalg.norm(VNw, axis=1), 1e-12)[:, None]
# k-means over place, colour and the way the surface faces, then every island on its own, then crumbs join a neighbour
ns_ = np.stack([smooth(VNw[TW].mean(1)[:, i], 6) for i in range(3)], 1); X = np.c_[C / .125, lab / .075, ns_ / 1.5]; rng = np.random.default_rng(0); K = 130; p = area / area.sum(); ctr = X[rng.choice(len(X), K, p=p)]
def assign(X, ctr): return np.concatenate([((x[:, None] - ctr[None]) ** 2).sum(-1).argmin(1) for x in np.array_split(X, max(1, len(X) // 40000))])
sub = rng.choice(len(X), 30000, p=p)
for _ in range(12):
    a = assign(X[sub], ctr)
    for c in range(K):
        if (a == c).any(): ctr[c] = X[sub][a == c].mean(0)
L = assign(X, ctr); E = np.sort(np.concatenate([TW[:, [0, 1]], TW[:, [1, 2]], TW[:, [2, 0]]]), 1); ef = np.tile(np.arange(len(T)), 3); key = E[:, 0] * nw + E[:, 1]; o = np.argsort(key, kind="stable"); s = np.where(key[o][1:] == key[o][:-1])[0]; A, B = ef[o][s], ef[o][s + 1]
def islands(L):
    q = np.arange(len(T)); m = L[A] == L[B]; a, b = A[m], B[m]
    for _ in range(3000):
        n = q.copy(); np.minimum.at(n, a, q[b]); np.minimum.at(n, b, q[a]); n = n[n]
        if (n == q).all(): break
        q = n
    return np.unique(q, return_inverse=True)[1]
P = islands(L); tot = area.sum()
for lim in (.0005, .0012, .0024):
    for _ in range(4):
        ar = np.bincount(P, area); small = ar < lim * tot; m = P[A] != P[B]; a, b = P[np.r_[A[m], B[m]]], P[np.r_[B[m], A[m]]]; q = small[a]; a, b = a[q], b[q]
        if not len(a): break
        u, ct = np.unique(a * len(ar) + b, return_counts=True); ua, ub = u // len(ar), u % len(ar); mc = np.stack([np.bincount(P, area * lab[:, i]) for i in range(3)], 1) / np.maximum(ar, 1e-12)[:, None]; sc = ct * np.exp(-np.linalg.norm(mc[ua] - mc[ub], axis=1) * 9); to = np.arange(len(ar)); o = np.argsort(sc); to[ua[o]] = ub[o]; to = np.where(small, to, np.arange(len(ar))); cyc = (to[to] == np.arange(len(ar))) & (to > np.arange(len(ar))); to[cyc] = np.arange(len(ar))[cyc]; P = np.unique(to[to[P]], return_inverse=True)[1]
# loose crumbs without neighbours: nearest patch that is big enough
ar = np.bincount(P, area); sm = ar < .0009 * tot; big = np.where(~sm[P])[0][::7]; bt = BVHTree.FromPolygons(F.tolist(), T[big].tolist()); 
for c in np.where(sm)[0]: i = np.where(P == c)[0]; P[i] = P[big[bt.find_nearest(Vector(C[i].mean(0)))[2]]]
P = np.unique(P, return_inverse=True)[1]; nP = P.max() + 1; bvh = BVHTree.FromPolygons(F.tolist(), T.tolist()); n = 500; S = VW["span"] * k; ids = {}
for v, q in VW["views"].items():
    R, D = np.array(q["right"]), np.array(q["toward"]); G = np.full((n, n), -1); dv = Vector(-D)
    for j in range(n):
        for i in range(n):
            o_ = R * ((i + .5) / n - .5) * S + D * 5; o_[2] = VW["mid"] * k + (.5 - (j + .5) / n) * S; h_ = bvh.ray_cast(Vector(o_), dv)
            if h_[2] is not None: G[j, i] = h_[2]
    ids[v] = G
# inner walls: patches from which hardly any line of sight gets out
i = np.arange(64) + .5; ph = np.arccos(1 - 2 * i / 64); th = np.pi * (1 + 5 ** .5) * i; DR = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1); hidden = np.zeros(nP, bool); rg = np.random.default_rng(2)
for p_ in range(nP):
    fs = np.where(P == p_)[0]; fs = rg.choice(fs, min(80, len(fs)), replace=False); out = sum(any(bvh.ray_cast(Vector(C[f_] + q * 2e-3), Vector(q))[2] is None for q in DR) for f_ in fs); hidden[p_] = out < .06 * len(fs)
print(f"PATCH {hidden.sum()} inner patches, {100 * area[hidden[P]].sum() / area.sum():.0f}% of the surface, left out")
np.savez(d + "/patches.npz", hidden=hidden, P=P, C=C, N=N, area=area, col=cs, TW=TW, **{"face_" + v: G for v, G in ids.items()}); seen = np.unique(np.concatenate([P[G[G >= 0]] for G in ids.values()])); print(f"PATCH {nP} patches, {len(seen)} seen in the views, {time.time() - t0:.0f} s")
