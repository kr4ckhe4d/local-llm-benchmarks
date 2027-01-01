"""Lays each eye on the face: a small patch that follows the surface, with the outline of the lids and the iris in metres -> web/eyes.json
pytools/bin/python eyeset.py CHARDIR (after camera.py, paint.py and eyes.py)"""
import sys, json, os, numpy as np, cv2
from PIL import Image
from camera import Figure, picture, render, rot
d = sys.argv[1]; J = json.load(open(f"{d}/eyes.json")); E = J["eyes"]; front = J.get("view") == "front"; out = []; os.makedirs(f"{d}/web", exist_ok=True)
lin = lambda h: (np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.) ** 2.2
if E:
    fig = Figure(d); rgb, m = picture(d); c0 = np.array(J["camera"]) if front else np.load(f"{d}/camera.npz")["head"]; c = c0.copy(); U = 1 if front else 3; m = np.zeros(J["size"][::-1]) if front else m; c[4:] *= U; H, W = m.shape[0] * U, m.shape[1] * U; fl = np.load(f"{d}/web/painted.npz")["flow"]; fl = np.zeros((*m.shape, 2), np.float32) if front else fl; fig.base = np.asarray(Image.open(f"{d}/web/base.png").convert("RGB")); im, zb, ti, _ = render(fig, c, W, H); R = rot(*c[:3]); head = fig.fit["M"][[str(x) for x in fig.fit["names"]].index("Head"), :3, 3]
    def onfig(q):   # a place in the picture -> the pixel of the figure that shows it
        p = q.copy()
        for _ in range(12): f = np.stack([cv2.remap(fl[..., i], p[None, :, 0].astype(np.float32), p[None, :, 1].astype(np.float32), cv2.INTER_LINEAR)[0] for i in (0, 1)], 1); p = q - f
        return p * U
    def at(p, z): return np.stack([(p[:, 0] - c[5]) * z / c[4], (p[:, 1] - c[6]) * z / c[4], (z - 1) / c[3]], 1) @ R + [0, 0, fig.H / 2]
    for e in E:
        L = np.array([e["corner_left"], *e["upper"], e["corner_right"], *e["lower"][::-1]], float); ic = np.array(e["iris_centre"], float); w = np.linalg.norm(L[6] - L[0]); mid = (L.min(0) + L.max(0)) / 2; n = 33; g = np.linspace(-.85, .85, n); gy, gx = np.meshgrid(g, g, indexing="ij"); G = np.stack([gx.ravel(), gy.ravel()], 1) * w + mid
        s = .1 * w * U; pm = onfig(mid[None])[0]; r = int(w * U * 1.6); x0, y0 = int(pm[0]) - r, int(pm[1]) - r; D = zb[y0:y0 + 2 * r, x0:x0 + 2 * r].copy(); inner = D[r - int(w * U * .35):r + int(w * U * .35), r - int(w * U * .35):r + int(w * U * .35)]; z0 = np.median(inner[inner < 9]); ok = (np.abs(D - z0) / c[3] < .6 * w / c0[4]).astype(np.float32); D[ok == 0] = 0; bl = lambda a: cv2.GaussianBlur(a.astype(np.float32), (0, 0), s); sm = bl(D) / (bl(ok) + 1e-4); sm[bl(ok) < .05] = z0; near = np.where(ok > 0, D, 99.); near = cv2.erode(near.astype(np.float32), np.ones((3, 3))); depth = np.minimum(sm, np.maximum(near, sm - .12 * w / c0[4] * c[3])) - .0006 * c[3]; depth = cv2.GaussianBlur(depth.astype(np.float32), (0, 0), 1.5)
        def put(q): p = onfig(q); z = cv2.remap(depth, (p[None, :, 0] - x0).astype(np.float32), (p[None, :, 1] - y0).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[0]; return at(p, z), p
        P, px = put(G); Q = P.reshape(n, n, 3); A = np.cross(np.diff(Q, axis=1)[:-1].reshape(-1, 3), np.diff(Q, axis=0)[:, :-1].reshape(-1, 3)).sum(0); N = A / np.linalg.norm(A); N = N if N @ R[2] < 0 else -N
        LP, lp = put(L); ic3, _ = put(ic[None]); ax = LP[6] - LP[0]; ax -= N * (ax @ N); wid = np.linalg.norm(ax); ax /= wid; up = np.cross(N, ax); up = up if up[2] > 0 else -up; o = (LP[0] + LP[6]) / 2; pl = lambda X: np.stack([(X - o) @ ax, (X - o) @ up], 1)
        lc = pl(LP); uu = np.linspace(-wid / 2, wid / 2, 48)
        def curve(a):   # a smooth lid through the seven points, flat-topped only if the points say so
            a = a[np.argsort(a[:, 0])]; t = np.linspace(-1, 1, 48); B = np.stack([(1 - t ** 2) * t ** k for k in range(4)], 1); ta = np.clip(a[:, 0] / (wid / 2), -1, 1); X = np.stack([(1 - ta ** 2) * ta ** k for k in range(4)], 1); return B @ np.linalg.solve(X.T @ X + .02 * np.diag([0, 1, 1, 2.]), X.T @ a[:, 1])
        hi, lo = curve(lc[1:6]), curve(lc[7:12]); hi = np.maximum(hi, lo + .0002); i2 = pl(ic3)[0]; above = onfig(ic[None] - [[0, 1.6 * (ic[1] - L[3][1])]])[0]; q = np.stack([onfig(L[i][None] + (L[i] - mid)[None] * .55)[0] for i in (2, 3, 4)]); col = np.median([im[int(np.clip(b, 0, H - 1)), int(np.clip(a, 0, W - 1))] for a, b in q], 0) ** 2.2
        out.append(dict(pos=np.round(P[:, [0, 2, 1]] * [1, 1, -1], 5).ravel().tolist(), uv=np.round(pl(P), 5).ravel().tolist(), n=n, width=round(float(wid), 5), upper=np.round(hi, 5).tolist(), lower=np.round(lo, 5).tolist(), iris=[round(float(v), 5) for v in i2], radius=float(e["iris_radius"] / c0[4] * z0), colour=lin(e["iris_colour"]).tolist(), white=lin(e["white_colour"]).tolist(), lid=col.tolist()))
    if front:   # a blurred 3D eye says where the eye is, not where it looks: both look straight ahead, and neither stares
        for o in out: h_, l_ = np.array(o["upper"]), np.array(o["lower"]); mi = (h_ + l_) / 2; g = min(1, .42 * o["width"] / max((h_ - l_).max(), 1e-6)); o.update(upper=np.round(mi + (h_ - mi) * g, 5).tolist(), lower=np.round(mi + (l_ - mi) * g, 5).tolist(), iris=[0., round(float(mi[20:28].mean() + .06 * o["width"]), 5)])
    r = [o["radius"] for o in out]; lim = [min(.34 * o["width"], .75 * (max(o["upper"]) - min(o["lower"]))) for o in out]; rr = np.clip(max(r) * .5 + np.mean(r) * .5, min(r), max(r)); col = np.mean([o["colour"] for o in out], 0); wh = np.mean([o["white"] for o in out], 0); wh = (wh * .4 + wh.mean() * .6); wh *= np.clip(wh.mean(), .42, .66) / max(wh.mean(), 1e-3)
    for o, l in zip(out, lim): o.update(radius=round(float(min(rr, l)), 5), colour=np.round(np.clip(col * .8, .006, 1), 4).tolist(), white=np.round(wh, 4).tolist(), lid=[*np.round(o["lid"], 4).tolist(), int(front)])
json.dump(out, open(f"{d}/web/eyes.json", "w")); print(f"EYES {len(out)} set:", [dict(width_mm=round(o["width"] * 1000), open_mm=round((max(o["upper"]) - min(o["lower"])) * 1000), iris_mm=round(o["radius"] * 2000, 1)) for o in out])
