"""Where a new piece sits, the figure's old surface is pressed smooth and a little lower (a held thing is taken away)."""
import numpy as np, re
def strandy(p): return p.get("style", "loose") == "loose" and not re.search(r'beard|moustache|mustache|braid|plait|dread|bun\b|ponytail|topknot|mane|fur', p["name"], re.I)   # long loose hair becomes strands; hair with a shape of its own stays solid
def anchored(V, T, near, reach=1.2, gap=.8):
    """Which faces of a new piece hang on to something: shapes that touch the figure, or touch a shape that does. near(points) -> distance to the figure in cm."""
    n = len(V); q = np.arange(n); _, w = np.unique(np.round(V * 200).astype(np.int64), axis=0, return_inverse=True); w = w.ravel(); first = np.full(w.max() + 1, n); np.minimum.at(first, w, q); q = first[w]; e = np.r_[T[:, :2], T[:, 1:]]
    while True:
        m = np.minimum(q[e[:, 0]], q[e[:, 1]]); r = q.copy(); np.minimum.at(r, q[e[:, 0]], m); np.minimum.at(r, q[e[:, 1]], m); r = r[r]; r = np.minimum(r, r[first[w]])
        if (r == q).all(): break
        q = r
    ids = np.unique(q[T[:, 0]]); rng = np.random.default_rng(0); pts = []
    for i in ids: k = np.where(q == i)[0]; pts.append(V[k if len(k) <= 300 else rng.choice(k, 300, replace=False)])
    ok = np.array([near(x).min() < reach for x in pts]); todo = True
    while todo and ok.any() and not ok.all():
        todo = False; K = np.concatenate([x for x, o in zip(pts, ok) if o])
        for i in np.where(~ok)[0]:
            if min(((K[None] - x[:, None]) ** 2).sum(-1).min() for x in np.array_split(pts[i], 6) if len(x)) < gap * gap: ok[i] = todo = True
    return np.isin(q[T[:, 0]], ids[ok]), int((~ok).sum())
def tuck(F, T, z, kind, depth=.25):
    F = F.copy(); i = np.unique(T[z["faces"]]); R, o = z["rot"], z["org"]; q = (F[i] - o) @ R * 100
    if kind == "held": F[i] = o; return F
    r = np.hypot(q[:, 0], q[:, 1]); a = np.degrees(np.arctan2(q[:, 0], -q[:, 1])) % 360; Rt = z["R"]; nz, na = Rt.shape; zl, zh = float(z["zlo"]), float(z["zhi"]); u = a / 360 * na; v = np.clip((q[:, 2] - zl) / max(zh - zl, 1e-6), 0, 1) * (nz - 1); j = u.astype(int) % na; g = u - np.floor(u); k = np.minimum(v.astype(int), nz - 2); f = v - k; j2 = (j + 1) % na
    t = (Rt[k, j] * (1 - g) + Rt[k, j2] * g) * (1 - f) + (Rt[k + 1, j] * (1 - g) + Rt[k + 1, j2] * g) * f - depth; s = np.minimum(1, t / np.maximum(r, 1e-6)); q[:, 0] *= s; q[:, 1] *= s; q[:, 2] = np.clip(q[:, 2], zl, zh); F[i] = o + q @ R.T / 100; return F
