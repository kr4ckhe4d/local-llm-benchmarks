"""The modelling kit Qwen4 writes costume pieces with. All sizes in centimetres.
A point ON the piece is (a, z, lift): a = angle in degrees round the piece (0 = front, 90 = the figure's left, 180 = back, -90 = its right),
z = height (0 = middle of the piece, up is +), lift = how far above the surface of the piece it lies."""
import numpy as np, math
pi = math.pi
MATS = {"gold": ((.56, .34, .085), 1, .32), "old_gold": ((.30, .185, .062), 1, .46), "bronze": ((.25, .135, .055), 1, .44), "copper": ((.46, .19, .10), 1, .36), "silver": ((.60, .60, .58), 1, .3), "steel": ((.36, .37, .38), 1, .34), "iron": ((.12, .12, .125), 1, .5), "leather": ((.105, .052, .026), 0, .62), "dark_leather": ((.035, .022, .015), 0, .6), "light_leather": ((.26, .15, .075), 0, .65), "wood": ((.14, .075, .038), 0, .6), "bone": ((.60, .50, .34), 0, .5), "cloth_white": ((.55, .50, .42), 0, .9), "cloth_red": ((.22, .018, .015), 0, .85), "cloth_dark": ((.03, .027, .03), 0, .9), "gem_blue": ((.02, .11, .32), 0, .06), "gem_red": ((.32, .006, .015), 0, .06), "gem_green": ((.01, .20, .08), 0, .06), "gem_white": ((.62, .70, .76), 0, .06), "black": ((.012, .012, .012), 0, .5)}   # linear light
def look(name):
    """colour (linear), metal, roughness of a material by name; rgb_r_g_b carries the numbers as one reads them off a screen"""
    if name in MATS: return [*MATS[name][0], MATS[name][1], MATS[name][2]]
    return [*[float(x) ** 2.2 for x in name.split("_")[1:4]], 0, .6]
def _n(a): return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
def _grid(a, b, wrap): return [(i * b + j, i * b + (j + 1) % b, (i + 1) * b + (j + 1) % b, (i + 1) * b + j) for i in range(a - 1) for j in range(b if wrap else b - 1)]
def _smooth(C, n):
    C = np.asarray(C, float)
    if len(C) < 3: t = np.linspace(0, 1, n)[:, None]; return C[0] * (1 - t) + C[-1] * t
    Q = np.vstack([2 * C[0] - C[1], C, 2 * C[-1] - C[-2]]); o = []
    for i in range(1, len(Q) - 2): t = np.linspace(0, 1, 12, endpoint=i == len(Q) - 3)[:, None]; a, b, c, d = Q[i - 1:i + 3]; o.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    o = np.vstack(o); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(o, axis=0), axis=1))]; t = np.linspace(0, s[-1], n); return np.stack([np.interp(t, s, o[:, k]) for k in range(o.shape[1])], 1)
class Kit:
    def __init__(s, R, zlo, zhi): s.R = np.asarray(R); s.zlo, s.zhi = zlo, zhi; s.height = zhi - zlo; s.P = []
    def _m(s, m):
        if isinstance(m, str) and m in MATS: return m
        if isinstance(m, (tuple, list)) and len(m) == 3: k = "rgb_" + "_".join(f"{float(x):.2f}" for x in m); MATS[k] = (tuple(look(k)[:3]), 0, .6); return k
        raise ValueError(f"unknown material {m!r}; use one of {', '.join(k for k in MATS if not k.startswith('rgb'))} or an (r, g, b) tuple from 0 to 1")
    def _add(s, V, F, m):
        V = np.asarray(V, float)
        if not np.isfinite(V).all(): raise ValueError("a shape has impossible numbers in it")
        if sum(len(p[1]) for p in s.P) + len(F) > 220000: raise ValueError("too many faces: use fewer or simpler shapes")
        s.P.append((V, F, s._m(m)))
    def radius(s, a, z):
        """distance of the surface from the middle axis at angle a and height z"""
        a, z = np.broadcast_arrays(np.asarray(a, float), np.asarray(z, float)); nz, na = s.R.shape; u = (a / 360 * na) % na; v = np.clip((z - s.zlo) / max(s.height, 1e-6), 0, 1) * (nz - 1); i = np.minimum(v.astype(int), nz - 2); f = v - i; j = u.astype(int) % na; g = u - np.floor(u); k = (j + 1) % na; return (s.R[i, j] * (1 - g) + s.R[i, k] * g) * (1 - f) + (s.R[i + 1, j] * (1 - g) + s.R[i + 1, k] * g) * f
    def at(s, a, z, lift=0.):
        """x, y, z of a point on the piece"""
        a, z, lift = np.broadcast_arrays(*(np.asarray(q, float) for q in (a, z, lift))); r = s.radius(a, z) + lift; t = np.radians(a); return np.stack([r * np.sin(t), -r * np.cos(t), z], -1)
    def _nor(s, a, z): e = s.at(np.asarray(a) + 2, z) - s.at(np.asarray(a) - 2, z); h = s.at(a, np.asarray(z) + .3) - s.at(a, np.asarray(z) - .3); return _n(np.cross(_n(e), _n(h)))
    def _sweep(s, C, N, w, h, m, sec=10):
        n = len(C); T = _n(np.gradient(C, axis=0)); B = _n(np.cross(T, N)); U = _n(np.cross(B, T)); w, h = np.broadcast_to(w, n), np.broadcast_to(h, n); q = np.arange(sec) * 2 * pi / sec; V = C[:, None] + B[:, None] * (w[:, None] * np.cos(q))[..., None] + U[:, None] * (h[:, None] * np.sin(q))[..., None]; V = np.vstack([V.reshape(-1, 3), C[:1], C[-1:]]); s._add(V, _grid(n, sec, True) + [(n * sec, (j + 1) % sec, j) for j in range(sec)] + [(n * sec + 1, (n - 1) * sec + j, (n - 1) * sec + (j + 1) % sec) for j in range(sec)], m)
    # ---- on the surface
    def band(s, z0, z1, mat, thick=.4, a0=-180, a1=180, lift=0., bevel=.15):
        """a flat band or cuff round the piece from height z0 to z1 (a0..a1 to leave an opening)"""
        full = a1 - a0 >= 359.9; na = max(8, int((a1 - a0) / 4)); A = np.linspace(a0, a1, na, endpoint=not full); z0, z1 = min(z0, z1), max(z0, z1); b = min(bevel, (z1 - z0) * .3, thick * .6); k = max(2, int((z1 - z0) / .8)); zs = np.r_[z0, z0, z0 + b, np.linspace(z0 + b, z1 - b, k)[1:-1], z1 - b, z1, z1]; ls = np.r_[-.3, thick - b, [thick] * (len(zs) - 4), thick - b, -.3]; V = np.stack([s.at(A, z, lift + l) for z, l in zip(zs, ls)], 1); nz = len(zs); V = V.reshape(-1, 3); F = [(i * nz + j, i * nz + (j + 1) % nz, ((i + 1) % na) * nz + (j + 1) % nz, ((i + 1) % na) * nz + j) for i in range(na if full else na - 1) for j in range(nz)]
        if not full: F += [tuple(range(nz))[::-1], tuple((na - 1) * nz + j for j in range(nz))]
        s._add(V, F, mat)
    def ring(s, z, mat, r=.3, lift=.2, a0=-180, a1=180): """a round bar that runs round the piece at height z"""; s.line([(a, z) for a in np.linspace(a0, a1, max(6, int((a1 - a0) / 6)))], mat, r, r, lift)
    def rope(s, z, mat, r=.35, lift=.25, twists=40):
        """a twisted rope round the piece"""
        q = np.linspace(0, 2 * pi, 360); 
        for p in (0, pi): a = np.degrees(q) - 180; C = s.at(a, z + r * .55 * np.sin(q * twists + p), lift + r * .55 * np.cos(q * twists + p)); s._sweep(C, s._nor(a, z + 0 * a), r * .62, r * .62, mat, 7)
    def line(s, pts, mat, w=.25, h=.2, lift=.15, taper=False):
        """a raised line that lies on the surface through the points [(a, z), ...]; w, h = half width and half height; taper = pointed end"""
        pts = np.asarray(pts, float)[:, :2]; C = _smooth(pts * [.2, 1], max(8, min(240, 8 * len(pts)))) * [5, 1]; t = np.linspace(0, 1, len(C)); k = np.maximum((1 - t ** 2.5), .05) if taper else 1.; s._sweep(s.at(C[:, 0], C[:, 1], lift), s._nor(C[:, 0], C[:, 1]), w * k, h * k, mat)
    def plate(s, outline, mat, thick=.4, lift=.1, dome=.0, rim=None):
        """a plate that follows the surface; outline = [(a, z), ...] round its edge; dome = extra height in its middle; rim = material of a raised edge"""
        O = np.asarray(outline, float)[:, :2]; O = np.vstack([O, O[:1]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(O * [.2, 1], axis=0), axis=1))]; t = np.linspace(0, d[-1], 97)[:-1]; E = np.stack([np.interp(t, d, O[:, k]) for k in (0, 1)], 1); c = E.mean(0); n = len(E); V = []; K = np.linspace(1, 0, 12)[:-1]
        V.append(s.at(E[:, 0], E[:, 1], lift - .3))
        for k in K: q = c + (E - c) * k; V.append(s.at(q[:, 0], q[:, 1], lift + thick + dome * (1 - k ** 2)))
        V = np.vstack(V + [s.at(c[0], c[1], lift + thick + dome)[None]]); F = _grid(len(K) + 1, n, True); b = len(K) * n; F += [(b + j, b + (j + 1) % n, len(V) - 1) for j in range(n)]; s._add(V, F, mat)
        if rim: e = np.vstack([E, E[:2]]); s._sweep(s.at(e[:, 0], e[:, 1], lift + thick), s._nor(e[:, 0], e[:, 1]), .22, .2, rim, 8)
    def stud(s, a, z, mat, r=.4, h=None, lift=.1): """a round stud"""; s._ell(s.at(a, z, lift), s._nor(a, z), r, r, r * .7 if h is None else h, mat)
    def studs(s, z, count, mat, r=.35, a0=-180, a1=180, lift=.1):
        """a row of studs round the piece"""
        for a in np.linspace(a0, a1, count, endpoint=a1 - a0 < 359.9): s.stud(float(a), z, mat, r, lift=lift)
    def gem(s, a, z, mat="gem_blue", w=.8, h=1.1, lift=.2, setting="gold"):
        """an oval stone in a metal setting; w, h = half width and half height"""
        n = np.asarray(s._nor(a, z)); p = s.at(a, z, lift); u = _n(np.cross([0, 0, 1.], n)); v = np.cross(n, u); s._ell(p, n, w, h, min(w, h) * .6, mat); q = np.linspace(0, 2 * pi, 33); C = p + np.outer(np.cos(q) * w * 1.08, u) + np.outer(np.sin(q) * h * 1.08, v); s._sweep(C, np.broadcast_to(n, C.shape), .14 * max(w, h) + .05, .14 * max(w, h) + .08, setting, 8)
    def scroll(s, a, z, size, mat, turn=1, angle=0., w=None, lift=.1):
        """a carved spiral scroll; size = its radius, turn = 1 or -1 for the direction, angle = where its stem points (degrees)"""
        ph = np.linspace(0, 2.6 * pi, 46); r = size * (1 - .84 * (ph / ph[-1]) ** .8); q = math.radians(angle) + turn * ph; X, Z = r * np.cos(q), r * np.sin(q); R = float(s.radius(a, z)); A = a + np.degrees(X / max(R, .5)); t = np.linspace(0, 1, 46); w = w or size * .2; k = np.minimum(1, t / .15 + .2) * (1 - .55 * t); s._sweep(s.at(A, z + Z, lift), s._nor(A, z + Z), w * k, w * .9 * k, mat); s.stud(float(A[-1]), float(z + Z[-1]), mat, size * .22, lift=lift)
    # ---- free in space (x = the figure's left, y = back, z = up; so the front is at negative y)
    def _ell(s, c, n, rx, ry, rz, mat):
        n = _n(np.asarray(n, float)); u = np.cross([0, 0, 1.], n); u = _n(u) if np.linalg.norm(u) > 1e-3 else np.array([1., 0, 0]); v = np.cross(n, u); q = np.arange(18) * 2 * pi / 18; p = np.linspace(0, pi, 10); S = np.stack([np.outer(np.sin(p), np.cos(q)) * rx, np.outer(np.sin(p), np.sin(q)) * ry, np.outer(np.cos(p), np.ones(18)) * rz], -1).reshape(-1, 3); s._add(np.asarray(c) + S @ np.array([u, v, n]), _grid(10, 18, True), mat)
    def ball(s, x, y, z, r, mat): """a ball; r may be (rx, ry, rz)"""; r = r if isinstance(r, (tuple, list)) else (r, r, r); s._ell((x, y, z), (0, 0, 1), r[0], r[1], r[2], mat)
    def tube(s, points, r, mat, flat=1.):
        """a smooth bar through points [(x, y, z), ...]; r = radius, or one radius for every point; flat < 1 makes it flatter"""
        P = np.asarray(points, float)[:, :3]; n = max(12, min(300, 10 * len(P))); C = _smooth(P, n); r = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(np.atleast_1d(r))), np.atleast_1d(r)); T = _n(C[-1] - C[0] + 1e-9); N = np.cross(T, [1., 0, 0]); N = N if np.linalg.norm(N) > .2 else np.cross(T, [0, 1., 0]); s._sweep(C, np.broadcast_to(_n(N), C.shape), np.maximum(r, .01), np.maximum(r * flat, .01), mat, 12)
    def lathe(s, profile, mat, x=0., y=0.):
        """a turned shape round an upright axis; profile = [(radius, z), ...]"""
        P = np.asarray(profile, float); q = np.arange(48) * 2 * pi / 48; V = np.stack([x + np.outer(P[:, 0], np.cos(q)), y + np.outer(P[:, 0], np.sin(q)), np.outer(P[:, 1], np.ones(48))], -1); s._add(V.reshape(-1, 3), _grid(len(P), 48, True), mat)
    def blade(s, spine, widths, thick, mat, edge="silver"):
        """a blade in the x-z plane: spine = [(x, z), ...], widths = full width at each of those points, thick = thickness in the middle, sharp at both edges"""
        S = np.asarray(spine, float); n = max(40, 8 * len(S)); C = _smooth(S, n); w = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(widths)), widths) / 2; T = _n(np.gradient(C, axis=0)); B = np.stack([T[:, 1], -T[:, 0]], 1); u = np.array([-1, -.72, 0, .72, 1, .72, 0, -.72]); h = np.array([0, .55, 1, .55, 0, -.55, -1, -.55]) * thick / 2; V = np.stack([C[:, None, 0] + B[:, None, 0] * w[:, None] * u, np.broadcast_to(h, (n, 8)) * np.minimum(1, w / max(w.max(), 1e-6) * 3)[:, None], C[:, None, 1] + B[:, None, 1] * w[:, None] * u], -1).reshape(-1, 3); G = np.array(_grid(n, 8, True)); e = np.isin(np.arange(len(G)) % 8, (0, 3, 4, 7)); s._add(V, [tuple(x) for x in G[~e]], mat); s._add(V, [tuple(x) for x in G[e]], edge)
if __name__ == "__main__":   # kit.py SURFACE.npz CODE.py OUT.npz : runs one piece (inside the sandbox)
    import sys, traceback
    z = np.load(sys.argv[1]); k = Kit(z["R"], float(z["zlo"]), float(z["zhi"])); src = open(sys.argv[2]).read(); g = {"np": np, "math": math}
    try: exec(compile(src, "piece", "exec"), g); g["build"](k); assert k.P, "build(k) made no shapes"
    except BaseException as e: t = traceback.extract_tb(e.__traceback__); ln = [x.lineno for x in t if x.filename == "piece"]; print(f"ERROR {type(e).__name__}: {e}" + (f" (line {ln[-1]}: {src.splitlines()[ln[-1] - 1].strip()})" if ln else "")); sys.exit(3)
    V = np.vstack([p[0] for p in k.P]); o = np.cumsum([0] + [len(p[0]) for p in k.P[:-1]]); ms = list(dict.fromkeys(p[2] for p in k.P)); T, M = [], []
    for (v, F, m), b in zip(k.P, o):
        for f in F: [(T.append((f[0] + b, f[i] + b, f[i + 1] + b)), M.append(ms.index(m))) for i in range(1, len(f) - 1)]
    np.savez(sys.argv[3], V=V, T=np.array(T), M=np.array(M), mats=ms, props=np.array([[*MATS[m][0], MATS[m][1], MATS[m][2]] for m in ms])); print(f"OK {len(T)} faces, {len(k.P)} shapes, size x {np.ptp(V[:, 0]):.1f} y {np.ptp(V[:, 1]):.1f} z {np.ptp(V[:, 2]):.1f} cm")
