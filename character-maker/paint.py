"""Paints the picture back onto the side of the figure it shows -> web/base.png (the figure's colours, sharper), paint.png to look at.
pytools/bin/python paint.py CHARDIR"""
import sys, time, os, json, numpy as np, cv2
from PIL import Image
from scipy.spatial import cKDTree
from concurrent.futures import ThreadPoolExecutor
from camera import Figure, picture, render, project, rot, raster
FACE = .7   # below this share of matching face the picture is not painted on it
LUM, CHROMA = .75, .35   # how much of the picture's broad light, and of its broad tint, is taken out again
blur = lambda a, s: cv2.GaussianBlur(a.astype(np.float32), (0, 0), s)
def mblur(a, m, s): w = blur(m, s) + 1e-4; return blur(a * (m[..., None] if a.ndim == 3 else m), s) / (w[..., None] if a.ndim == 3 else w)
sm = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def sample(a, x, y):
    n = len(x) // 30000 + 1; return np.concatenate([cv2.remap(a.astype(np.float32), u[None].astype(np.float32), v[None].astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[0] for u, v in zip(np.array_split(x, n), np.array_split(y, n))])
def grey(rgb, m):   # lightness with the local contrast evened out
    g = np.log(np.clip(rgb, 0, 1) ** .8 @ [.35, .5, .15] + .06); lo = mblur(g, m, 14); sd = np.sqrt(mblur((g - lo) ** 2, m, 14) + .004); return np.where(m > .5, np.clip(128 + 46 * (g - lo) / sd, 0, 255), 128).astype(np.uint8)
def flow(a, b):
    f = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); f.setFinestScale(1); f.setVariationalRefinementAlpha(40.); return f.calc(a, b, None)
def face_match(fig, rgb, m, c, lab, kinds):
    """how much of the 3D face finds itself in the picture, both ways (0..1)"""
    k = max(1, round(1800 / max(m.shape))); c = c.copy(); c[4:] *= k; H, W = m.shape[0] * k, m.shape[1] * k; P = np.clip(cv2.resize(rgb, (W, H), interpolation=cv2.INTER_CUBIC), 0, 1); M = cv2.resize(m, (W, H)); old, zb, ti, ba = render(fig, c, W, H); both = ((ti >= 0) & (M > .5)).astype(float); A, B = grey(old, both), grey(P, both); fw, bw = flow(A, B), flow(B, A); gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)); err = np.linalg.norm(fw + cv2.remap(bw, gx + fw[..., 0], gy + fw[..., 1], cv2.INTER_LINEAR), axis=-1)
    hz = fig.fit["M"][[str(x) for x in fig.fit["names"]].index("Head"), 2, 3]; skin = np.array([str(x) == "skin" for x in kinds])[lab] & (fig.C[:, 2] > hz) & (fig.N[:, 1] < -.2); q = (ti >= 0) & skin[np.maximum(ti, 0)] & (both > 0); return float((err[q] < .004 * H).mean()) if q.sum() > 200 else 1.
def main(d):
    t0 = time.time(); fig = Figure(d); rgb, m = picture(d); z = np.load(f"{d}/camera.npz"); k = max(1, round(1800 / max(m.shape))); H, W = m.shape[0] * k, m.shape[1] * k
    P = np.clip(cv2.resize(rgb, (W, H), interpolation=cv2.INTER_CUBIC), 0, 1); M = cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR); PE = P.copy()
    ej = json.load(open(f"{d}/eyes.json")) if os.path.exists(f"{d}/eyes.json") else {}; eyes = ej.get("eyes", []) if ej.get("view", "picture") == "picture" else []
    for e in eyes:   # the eyes go: they are drawn on the page, over skin
        L = np.array([e["corner_left"], *e["upper"], e["corner_right"], *e["lower"][::-1]], float); mid = L.mean(0); L = (L + (L - mid) * .16) * k; h = np.zeros((H, W), np.uint8); cv2.fillPoly(h, [np.round(L).astype(np.int32)], 1); w = np.ptp(L[:, 0]); h = cv2.dilate(h, np.ones((int(w * .07) | 1,) * 2, np.uint8)); x0, y0 = (L.min(0) - w * .6).astype(int).clip(0); x1, y1 = (L.max(0) + w * .6).astype(int); sl = np.s_[y0:y1, x0:x1]; f = cv2.inpaint((PE[sl] * 255).astype(np.uint8), h[sl], int(w * .1) + 2, cv2.INPAINT_TELEA) / 255.; a = blur(h[sl].astype(float), w * .03)[..., None]; a = np.maximum(a, h[sl][..., None]); f = np.where(a > 0, cv2.GaussianBlur(f.astype(np.float32), (0, 0), w * .02), f); PE[sl] = PE[sl] * (1 - a) + f * a
    TW = fig.base.shape[1]; TH = fig.base.shape[0]; _, tt, tb = raster(fig.texel[:, 0] - .5, fig.texel[:, 1] - .5, np.zeros(len(fig.uv)), fig.T, TW, TH); q = np.where(tt.ravel() >= 0)[0]; t = tt.ravel()[q]; b = tb.reshape(-1, 2)[q]; w = np.stack([1 - b.sum(1), b[:, 0], b[:, 1]], 1); VN = np.zeros_like(fig.F); [np.add.at(VN, fig.T[:, i], fig.N) for i in range(3)]; VN /= np.maximum(np.linalg.norm(VN, axis=1), 1e-9)[:, None]; X = np.einsum("ij,ijk->ik", w, fig.F[fig.T[t]]); NN = np.einsum("ij,ijk->ik", w, VN[fig.T[t]])
    n_ = [str(x) for x in fig.fit["names"]]; hz = fig.fit["M"][n_.index("Head"), 2, 3]; hx = fig.fit["M"][n_.index("Head"), 0, 3]; size = fig.H - hz; lay = {}
    for name, c in (("body", z["c"].copy()), ("head", z["head"].copy())): c[4:] *= k; lay[name] = layer(name, fig, d, P, PE, M, c, k, W, H, X, NN, t, t0)
    if ej.get("face", 1) < FACE:   # the picture shows this face from another side: it keeps the colours it has
        z_ = np.load(f"{d}/labels.npz"); skin = (np.array([str(x) == "skin" for x in z_["kinds"]])[z_["lab"]] & (fig.C[:, 2] > hz - .3 * size)).astype(float); near = cKDTree(fig.C[skin > 0]).query(fig.C, distance_upper_bound=.012)[0]; keep = np.isfinite(near).astype(float)
        for L in lay.values(): L["a"] = L["a"] * (1 - keep[t])
        print(f"PAINT the face is left alone: only {100 * ej['face']:.0f}% of it matches the picture")
    inhead = lambda Y: sm(Y[:, 2], hz - .22 * size, hz + .06 * size) * sm(-np.abs(Y[:, 0] - hx), -1.05 * size, -.8 * size); u, uf_ = inhead(X)[:, None], inhead(fig.C)[:, None]; A_, B_ = lay["body"], lay["head"]; a = A_["a"] * (1 - u[:, 0]) + B_["a"] * u[:, 0]; pc = (A_["pc"] * (A_["a"][:, None] + 1e-4) * (1 - u) + B_["pc"] * (B_["a"][:, None] + 1e-4) * u) / (A_["a"][:, None] * (1 - u) + B_["a"][:, None] * u + 1e-4); sh = A_["sh"] * (1 - uf_) + B_["sh"] * uf_; finish(fig, d, P, a, pc, sh, q, t, tt, lay, W, H, k, t0)
def layer(name, fig, d, P, PE, M, c, k, W, H, X, NN, t, t0):
    old, zb, ti, ba = render(fig, c, W, H); hit = ti >= 0; both = (hit & (M > .5)).astype(float)
    # the last few pixels: where each spot of the figure really lies in the picture
    A, B = grey(old, both), grey(P, both); fw, bw = flow(A, B), flow(B, A); gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)); back = cv2.remap(bw, gx + fw[..., 0], gy + fw[..., 1], cv2.INTER_LINEAR); err = np.linalg.norm(fw + back, axis=-1); size = np.linalg.norm(fw, axis=-1); lim = .012 * H
    ok = (both > 0) * np.exp(-(err / (.0022 * H)) ** 2) * (size < lim) + 1e-3 * (both > 0); fs = np.stack([mblur(fw[..., i], ok, .004 * H) for i in (0, 1)], -1); n = np.linalg.norm(fs, axis=-1, keepdims=True); fs *= np.minimum(1, lim / np.maximum(n, 1e-6)); trust = mblur((err < .004 * H).astype(float), both, .004 * H)
    Q = cv2.remap(PE.astype(np.float32), gx + fs[..., 0], gy + fs[..., 1], cv2.INTER_CUBIC); MQ = cv2.remap(M.astype(np.float32), gx + fs[..., 0], gy + fs[..., 1], cv2.INTER_LINEAR); Q = np.clip(Q, 0, 1)
    print(f"PAINT {name}: moved {np.median(size[both > 0]) / H * 100:.2f}% of the height in the middle case, {100 * (trust[both > 0] > .5).mean():.0f}% of the front matched both ways, {time.time() - t0:.0f} s")
    # the picture's own light: broad brightness mostly from the old colours, broad tint mostly from the picture
    good = both * (MQ > .9); R = np.log((old + .03) / (Q + .03)); lum = R.mean(-1); chroma = R - lum[..., None]; s = .022 * H; L = mblur(np.clip(lum, -1.6, 1.6), good, s); K = mblur(np.clip(chroma, -.6, .6), good, s); new = np.clip((Q + .03) * np.exp(LUM * L + CHROMA * K[..., None] if K.ndim == 2 else LUM * L[..., None] + CHROMA * K) - .03, 0, 1)
    hard = np.isin(np.load(f"{d}/labels.npz")["lab"], [i for i, k_ in enumerate(np.load(f"{d}/labels.npz")["kinds"]) if str(k_) == "hard"]); hm = blur((hit & hard[np.maximum(ti, 0)]).astype(float), 3)[..., None]; new = new * (1 - hm) + hm * np.clip((Q + .03) * np.exp(LUM * L[..., None] + .7 * K) - .03, 0, 1)
    shift = np.log((new + .03) / (old + .03))                                              # what the painting changes, for the places it doesn't reach
    # edges: stay off outlines and off anything behind another thing's edge
    near = cv2.erode(np.where(hit, zb, 9.).astype(np.float32), np.ones((7, 7))); edge = (np.where(hit, zb, 9.) - near) * 1. / c[3] > .03; inside = blur(cv2.erode((good * ~edge).astype(np.uint8), np.ones((5, 5), np.uint8)), 1.6)
    x, y, dz = project(c, X, fig.H); R3 = rot(*c[:3]); eye = np.array([0, 0, fig.H / 2]) - R3[2] / c[3]; v = eye - X; v /= np.linalg.norm(v, axis=1)[:, None]; face = (NN * v).sum(1)
    seen = (dz - sample(np.where(hit, zb, 9.), x, y)) / c[3] < .012; a = sm(face, .12, .42) * seen * np.clip(sample(inside, x, y), 0, 1) * sm(sample(trust, x, y), .03, .25)
    pc = sample(new, x, y); fx, fy, fz = project(c, fig.C, fig.H); sh = sample(blur(np.where(good[..., None] > 0, shift, 0), 3), fx, fy); return dict(a=a, pc=pc, sh=sh, c=c, hit=hit, old=old, flow=np.stack([cv2.resize(fs[..., i], (W // k, H // k), interpolation=cv2.INTER_AREA) / k for i in (0, 1)], -1).astype(np.float32))
def finish(fig, d, P, a, pc, sh, q, t, tt, lay, W, H, k, t0):
    TH, TW = tt.shape; flat = fig.base.reshape(-1, 3)[q] / 255.; print(f"PAINT {100 * (a > .5).mean():.0f}% of the surface painted, {time.time() - t0:.0f} s")
    # the rest takes over the change of tint of what was painted nearby on the same part
    lab = np.load(f"{d}/labels.npz")["lab"]; fa = np.bincount(t, a, len(fig.T)) / np.maximum(np.bincount(t, minlength=len(fig.T)), 1); fs_ = np.zeros((len(fig.T), 3)); wt = np.zeros(len(fig.T))
    def part(k):
        i = np.where(lab == k)[0]; p = i[fa[i] > .6]
        if len(p) < 50: return
        mean = np.median(sh[p], 0); tr = cKDTree(fig.C[p]); dd, j = tr.query(fig.C[i], k=min(24, len(p))); g = np.exp(-(dd / .03) ** 2) + 1e-6; loc = (sh[p][j] * g[..., None]).sum(1) / g.sum(1)[:, None]; f = np.exp(-(dd[:, 0] / .12) ** 2)[:, None]; fs_[i] = loc * f + mean * (1 - f); wt[i] = 1
    with ThreadPoolExecutor(6) as ex: list(ex.map(part, np.unique(lab)))
    rest = np.clip((flat + .03) * np.exp(np.clip(fs_[t].mean(1, keepdims=True), -.7, .3) + np.clip(fs_[t] - fs_[t].mean(1, keepdims=True), -.22, .22)) - .03, 0, 1); out = rest * (1 - a[:, None]) + pc * a[:, None]
    # slits too narrow for the camera take the colour painted on both sides of them
    fc = np.stack([np.bincount(t, out[:, i] * a, len(fig.T)) for i in range(3)], 1) / np.maximum(np.bincount(t, a, len(fig.T)), 1e-6)[:, None]; pf = np.where(fa > .7)[0]; uf = np.where(fa < .5)[0]; dd, j = cKDTree(fig.C[pf]).query(fig.C[uf], k=12, distance_upper_bound=.012); okk = np.isfinite(dd); jj = pf[np.where(okk, j, 0)]; g = np.exp(-(np.where(okk, dd, 9) / .005) ** 2); to = (fig.C[jj] - fig.C[uf][:, None]); to /= np.maximum(np.linalg.norm(to, axis=2), 1e-9)[..., None]; spread = 1 - np.linalg.norm((to * g[..., None]).sum(1), axis=1) / np.maximum(g.sum(1), 1e-9); gw = np.zeros(len(fig.T)); gc = np.zeros((len(fig.T), 3)); gw[uf] = sm(g.sum(1), .4, 2.) * sm(spread, .1, .35); gc[uf] = (fc[jj] * g[..., None]).sum(1) / np.maximum(g.sum(1), 1e-9)[:, None]; u_ = (gw[t] * (1 - a))[:, None]; out = out * (1 - u_) + gc[t] * u_; img = fig.base.astype(np.float32).reshape(-1, 3) / 255.; img[q] = out; img = img.reshape(TH, TW, 3)
    # a margin round every island, so no old colour shines through the seams
    have = tt >= 0
    for _ in range(4):
        n = cv2.blur(have.astype(np.float32), (3, 3)); f = cv2.blur(img * have[..., None], (3, 3)) / np.maximum(n, 1e-6)[..., None]; e = ~have & (n > 0); img[e] = f[e]; have |= e
    os.makedirs(f"{d}/web", exist_ok=True); Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)).save(f"{d}/web/base.png", compress_level=1); np.savez_compressed(f"{d}/web/painted.npz", flow=lay["head"]["flow"], a=fa.astype(np.float16))
    fig.base = (np.clip(img, 0, 1) * 255).astype(np.uint8); o = []
    for L in lay.values(): g = lambda i: np.where(L['hit'][..., None], i, .5); o.append(np.concatenate([g(P), g(L['old']), g(render(fig, L['c'], W, H)[0])], 1))
    Image.fromarray((np.concatenate(o, 0)[::1] * 255).astype(np.uint8)).save(f"{d}/paint.png"); print(f"PAINT done in {time.time() - t0:.0f} s")
if __name__ == "__main__": main(sys.argv[1])
