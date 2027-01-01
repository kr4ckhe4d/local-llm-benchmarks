"""From where was the picture taken? Turns the figure until its outline and colours lie on those of the picture -> camera.npz
pytools/bin/python camera.py CHARDIR"""
import sys, json, struct, io, time, pathlib, numpy as np, cv2
from PIL import Image
from numba import njit, prange
from scipy.optimize import minimize
from concurrent.futures import ThreadPoolExecutor

class Figure:
    """The TRELLIS.2 figure in metres, feet at 0, facing -Y, with its textures."""
    def __init__(s, d):
        b = open(f"{d}/figure.glb", "rb").read(); n = struct.unpack("<I", b[12:16])[0]; G = json.loads(b[20:20 + n]); B = b[28 + n:]; s.G = G
        def acc(i): a = G["accessors"][i]; v = G["bufferViews"][a["bufferView"]]; c = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]; t = np.dtype({5126: "f4", 5125: "u4", 5123: "u2", 5121: "u1"}[a["componentType"]]); o = v.get("byteOffset", 0) + a.get("byteOffset", 0); st = v.get("byteStride", 0) or t.itemsize * c; return np.ndarray((a["count"], c), t, B, o, (st, t.itemsize)).copy()
        p = G["meshes"][0]["primitives"][0]; g = acc(p["attributes"]["POSITION"]).astype(float); s.uv = acc(p["attributes"]["TEXCOORD_0"]).astype(float); s.T = acc(p["indices"]).reshape(-1, 3).astype(np.int64); fit = np.load(f"{d}/fit.npz"); s.fit = fit; F = fit["F"]; z = np.stack([g[:, 0], -g[:, 2], g[:, 1]], 1)
        assert len(z) == len(F); A = np.c_[z, np.ones(len(z))]; q = np.linalg.lstsq(A, F, rcond=None)[0]; assert np.abs(A @ q - F).max() < 2e-3, "points in another order"; s.F = F; s.T = fit["tri"]   # Blender drops empty triangles, and the labels count as Blender does
        def im(i): i = G["images"][G["textures"][i].get("source", G["textures"][i].get("extensions", {}).get("EXT_texture_webp", {}).get("source"))]; v = G["bufferViews"][i["bufferView"]]; o = v.get("byteOffset", 0); return np.asarray(Image.open(io.BytesIO(B[o:o + v["byteLength"]])).convert("RGB"))
        m = G["materials"][p["material"]]; s.base = im(m["pbrMetallicRoughness"]["baseColorTexture"]["index"]); h, w = s.base.shape[:2]; s.texel = s.uv * [w, h]; c = s.texel[s.T].mean(1).astype(int); sm = cv2.resize(s.base, (w // 4, h // 4), interpolation=cv2.INTER_AREA); s.col = sm[np.clip(c[:, 1] // 4, 0, h // 4 - 1), np.clip(c[:, 0] // 4, 0, w // 4 - 1)] / 255.; s.C = F[s.T].mean(1); s.N = np.cross(F[s.T[:, 1]] - F[s.T[:, 0]], F[s.T[:, 2]] - F[s.T[:, 0]]); s.N /= np.maximum(np.linalg.norm(s.N, axis=1), 1e-12)[:, None]; s.H = F[:, 2].max()

def rot(y, p, r):
    """rows: right, down, forward of a camera that looks at the figure's front, turned by yaw (its own right = figure's left), pitch and roll"""
    cy, sy, cp, sp, cr, sr = np.cos(y), np.sin(y), np.cos(p), np.sin(p), np.cos(r), np.sin(r); f = np.array([-sy * cp, cy * cp, -sp]); ri = np.array([cy, sy, 0.]); dn = np.cross(f, ri); return np.stack([cr * ri + sr * dn, -sr * ri + cr * dn, f])
def project(c, P, H):
    """c = yaw, pitch, roll, 1/distance, scale, x, y; the scale is pixels a metre at the figure's middle"""
    Q = (P - [0, 0, H / 2]) @ rot(*c[:3]).T; z = 1 + Q[:, 2] * c[3]; return c[4] * Q[:, 0] / z + c[5], c[4] * Q[:, 1] / z + c[6], z
@njit(cache=True, nogil=True)
def splat(x, y, z, col, W, H):
    zb = np.full((H, W), 1e9); im = np.zeros((H, W, 3))
    for i in range(len(x)):
        a, b = int(x[i]), int(y[i])
        if 0 <= a < W and 0 <= b < H and z[i] < zb[b, a]: zb[b, a] = z[i]; im[b, a] = col[i]
    return im, zb < 1e8
@njit(cache=True, nogil=True)
def raster(X, Y, Z, T, W, H):
    """nearest triangle and the place in it for every pixel"""
    zb = np.full((H, W), 1e9); ti = np.full((H, W), -1, np.int64); ba = np.zeros((H, W, 2))
    for t in range(len(T)):
        a, b, c = T[t]; x0, y0, x1, y1, x2, y2 = X[a], Y[a], X[b], Y[b], X[c], Y[c]; D = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(D) < 1e-12: continue
        for v in range(max(0, int(np.ceil(min(y0, y1, y2)))), min(H - 1, int(np.floor(max(y0, y1, y2)))) + 1):
            for u in range(max(0, int(np.ceil(min(x0, x1, x2)))), min(W - 1, int(np.floor(max(x0, x1, x2)))) + 1):
                s = ((u - x0) * (y2 - y0) - (x2 - x0) * (v - y0)) / D; q = ((x1 - x0) * (v - y0) - (u - x0) * (y1 - y0)) / D
                if s < -1e-9 or q < -1e-9 or s + q > 1 + 1e-9: continue
                z = Z[a] + s * (Z[b] - Z[a]) + q * (Z[c] - Z[a])
                if z < zb[v, u]: zb[v, u] = z; ti[v, u] = t; ba[v, u, 0] = s; ba[v, u, 1] = q
    return zb, ti, ba
def look(rgb, m, s):
    """lightness and two colours without the slow changes of light, so a lit picture compares with a bare texture"""
    g = np.clip(rgb, 0, 1) ** .5; L = np.stack([g.mean(-1), g[..., 0] - g[..., 1], (g[..., 0] + g[..., 1]) / 2 - g[..., 2]], -1); w = cv2.GaussianBlur(m.astype(float), (0, 0), s) + 1e-6; w2 = cv2.GaussianBlur(m.astype(float), (0, 0), s * 12) + 1e-6; return cv2.GaussianBlur(L * m[..., None], (0, 0), s) / w[..., None] - cv2.GaussianBlur(L * m[..., None], (0, 0), s * 12) / w2[..., None]
def picture(d):
    """the picture and its cut-out mask"""
    p = next(iter(sorted(pathlib.Path(d).glob("source.*"))), pathlib.Path(d) / "picture.png"); im = Image.open(p); a = np.asarray(im.convert("RGBA")).astype(float) / 255; cut = pathlib.Path(d) / "mask.png"
    m = a[..., 3] if a[..., 3].min() < .5 else np.asarray(Image.open(cut).convert("L").resize(im.size)) / 255. if cut.exists() else None
    if m is None: raise SystemExit("CAMERA the picture has no transparent background and there is no mask.png")
    return a[..., :3], m
def fit(fig, rgb, m, px=224):
    k = px / max(m.shape); W, H = round(m.shape[1] * k), round(m.shape[0] * k); M = cv2.resize(m, (W, H), interpolation=cv2.INTER_AREA) > .5; R = cv2.resize(rgb, (W, H), interpolation=cv2.INTER_AREA); A = look(R, M, 1.2); rng = np.random.default_rng(0); S = rng.permutation(len(fig.C))[:260000]; C, col = fig.C[S], fig.col[S]; ys, xs = np.where(M); box = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    def start(y, p, r, i):
        c = np.array([y, p, r, i, 1., 0, 0]); a, b, _ = project(c, C[::7], fig.H); s = (box[3] - box[2]) / (b.max() - b.min()); c[4] = s; c[5] = (box[0] + box[1]) / 2 - s * (a.max() + a.min()) / 2; c[6] = (box[2] + box[3]) / 2 - s * (b.max() + b.min()) / 2; return c
    def cost(c, full=False):
        if abs(c[3]) > .7 or c[3] < .02 or abs(c[1]) > .7 or abs(c[2]) > .35: return 9.
        x, y, z = project(c, C, fig.H); im, h = splat(x, y, z, col, W, H); h = cv2.morphologyEx(h.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0; iou = (h & M).sum() / max((h | M).sum(), 1); q = h & M
        if q.sum() < 50: return 9.
        B = look(im, h & (im.sum(-1) > 0), 1.2); cc = np.mean([w * np.corrcoef(A[..., i][q], B[..., i][q])[0, 1] for i, w in enumerate((1.6, .8, .6))]); return (iou, cc) if full else (1 - iou) * 1.6 + (1 - cc) * .8
    with ThreadPoolExecutor(8) as ex:
        G = [start(np.radians(y), np.radians(p), 0, .3) for y in range(-60, 61, 5) for p in (-12, 0, 12)]; V = list(ex.map(cost, G)); best = [G[i] for i in np.argsort(V)[:6]]
        step = np.array([.07, .07, .03, .08, .02 * best[0][4], 2., 2.])
        def polish(c): r = minimize(cost, c, method="Nelder-Mead", options=dict(initial_simplex=np.r_[[c], c + np.diag(step)], maxiter=420, xatol=1e-4, fatol=1e-5)); r = minimize(cost, r.x, method="Nelder-Mead", options=dict(initial_simplex=np.r_[[r.x], r.x - np.diag(step * .4)], maxiter=300, xatol=1e-4, fatol=1e-5)); return r.fun, r.x
        R_ = sorted(ex.map(polish, best), key=lambda r: r[0])
    c = R_[0][1].copy(); iou, cc = cost(c, True); print(f"CAMERA turned {np.degrees(c[0]):.1f}, up {np.degrees(c[1]):.1f}, tilted {np.degrees(c[2]):.1f} degrees, {1 / c[3]:.1f} m away; outline {100 * iou:.1f}% the same, colours {cc:.2f}; the other starts ended at {[round(float(r[0]), 3) for r in R_]} and {[round(float(np.degrees(r[1][0]))) for r in R_]} degrees"); c[4:] /= k; return c, iou, cc
def fit_head(fig, rgb, m, c0, px=300):
    """the head again, by itself: TRELLIS.2 turns heads towards the viewer"""
    n = [str(x) for x in fig.fit["names"]]; h = fig.fit["M"][n.index("Head"), :3, 3]; size = fig.H - h[2]; near = fig.C[:, 2] > h[2] - .25 * size; near &= np.abs(fig.C[:, 0] - h[0]) < 1.1 * size; C, col = fig.C[near], fig.col[near]; S = np.random.default_rng(0).permutation(len(C))[:160000]; C, col = C[S], col[S]; o = np.array([h[0], h[1], (h[2] + fig.H) / 2])
    k = px / (2.2 * size * c0[4]); x, y, z = project(c0, o[None], fig.H); w = int(px); X0, Y0 = x[0] * k - w / 2, y[0] * k - w / 2; W_, H_ = round(m.shape[1] * k), round(m.shape[0] * k); A_ = cv2.warpAffine(rgb.astype(np.float32), np.array([[k, 0, -X0], [0, k, -Y0]]), (w, w), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR); M = cv2.warpAffine(m.astype(np.float32), np.array([[k, 0, -X0], [0, k, -Y0]]), (w, w)) > .5; A = look(A_, M, 1.5); gy, gx = np.mgrid[:w, :w]; c1 = c0.copy(); c1[4] *= k; c1[5] = c1[5] * k - X0; c1[6] = c1[6] * k - Y0
    def moved(p):   # turned about the head's own middle, then shifted and scaled
        c = c1.copy(); c[:3] += p[:3]; c[4] *= np.exp(p[3]); a, b, _ = project(c, o[None], fig.H); c[5] += w / 2 - a[0] + p[4]; c[6] += w / 2 - b[0] + p[5]; return c
    def cost(p, full=False):
        c = moved(p); x, y, z = project(c, C, fig.H); im, hh = splat(x, y, z, col, w, w); hh = cv2.morphologyEx(hh.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) > 0; neck = gy < project(c, np.array([[h[0], h[1], h[2]]]), fig.H)[1][0]; q = hh & M & neck; iou = q.sum() / max(((hh | M) & neck & (np.abs(gx - w / 2) < .42 * w)).sum(), 1)
        if q.sum() < 300: return 9.
        B = look(im, hh & (im.sum(-1) > 0), 1.5); cc = np.mean([v * np.corrcoef(A[..., i][q], B[..., i][q])[0, 1] for i, v in enumerate((1.6, .8, .6))]); return (iou, cc) if full else (1 - iou) * .8 + (1 - cc) * 1.6 + .15 * (p[0] ** 2 + 2 * p[1] ** 2 + 2 * p[2] ** 2) + .5 * p[3] ** 2
    with ThreadPoolExecutor(8) as ex:
        G = [np.array([np.radians(a), np.radians(b), 0, 0, 0, 0.]) for a in range(-60, 61, 6) for b in (-12, 0, 12)]; V = list(ex.map(cost, G)); st = np.array([.1, .1, .06, .05, 5, 5]); best = [np.zeros(6)] + [G[i] for i in np.argsort(V)[:5]]
        def go(p): r = minimize(cost, p, method="Nelder-Mead", options=dict(initial_simplex=np.r_[[p], p + np.diag(st)], maxiter=380, xatol=1e-4, fatol=1e-5)); return r.fun, r.x
        R_ = sorted(ex.map(go, best), key=lambda r: r[0])
    p = R_[0][1]; (i0, a0), (i1, a1) = cost(np.zeros(6), True), cost(p, True); c = moved(p); c[5] = (c[5] + X0) / k; c[6] = (c[6] + Y0) / k; c[4] /= k; print(f"CAMERA the head turned {np.degrees(p[0]):.1f}, up {np.degrees(p[1]):.1f}, tilted {np.degrees(p[2]):.1f} degrees from the body; outline {100 * i0:.0f} -> {100 * i1:.0f}%, colours {a0:.2f} -> {a1:.2f}; starts {[round(float(r[0]), 2) for r in R_]}"); return c
def render(fig, c, W, H):
    X, Y, Z = project(c, fig.F, fig.H); zb, ti, ba = raster(X, Y, Z, fig.T, W, H); im = np.zeros((H, W, 3)); q = ti >= 0; t = fig.T[ti[q]]; s, r = ba[q].T; w = np.stack([1 - s - r, s, r], 1); uv = (fig.texel[t] * w[..., None]).sum(1).astype(np.float32); im[q] = cv2.remap(fig.base, uv[None, :, 0] - .5, uv[None, :, 1] - .5, cv2.INTER_LINEAR)[0] / 255. if q.sum() < 32000 else np.concatenate([cv2.remap(fig.base, u[None, :, 0] - .5, u[None, :, 1] - .5, cv2.INTER_LINEAR)[0] for u in np.array_split(uv, q.sum() // 30000 + 1)]) / 255.; return im, zb, ti, ba
if __name__ == "__main__":
    t0 = time.time(); d = sys.argv[1]; fig = Figure(d); rgb, m = picture(d); old = np.load(f"{d}/camera.npz") if "head" in sys.argv else None; c, iou, cc = fit(fig, rgb, m) if old is None else (old["c"], old["iou"], old["colours"]); ch_ = fit_head(fig, rgb, m, c); H, W = m.shape; im, zb, ti, ba = render(fig, c, W, H); np.savez(f"{d}/camera.npz", c=c, head=ch_, size=[W, H], iou=iou, colours=cc)
    a = rgb * m[..., None] + .5 * (1 - m[..., None]); b = np.where(ti[..., None] >= 0, np.clip(im * 1.5, 0, 1), .5); ch = ((np.add.outer(np.arange(H) // 40, np.arange(W) // 40)) % 2)[..., None]; o = np.concatenate([a, b, a * ch + b * (1 - ch)], 1); Image.fromarray((o * 255).astype(np.uint8)).save(f"{d}/camera.png"); print(f"CAMERA done in {time.time() - t0:.0f} s")
