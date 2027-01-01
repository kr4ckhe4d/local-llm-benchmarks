"""Measures the costume pieces, and photographs them. blender -b --factory-startup --python pieces.py -- CHARDIR measure | shoot NAME=CODE.npz:OUT.png ...
measure: pieces/<part>-<n>/{surf.npz,flat.png,ruler.png,old.png}"""
import bpy, numpy as np, json, sys, os, time, re, math
from mathutils import Matrix, Vector as V
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); T0 = time.time(); arg = sys.argv[sys.argv.index("--") + 1:]; d, mode = arg[:2]; fit = np.load(d + "/fit.npz"); Z = np.load(d + "/labels.npz"); pc = np.load(d + "/patches.npz"); ch = json.load(open(d + "/character.json")); parts = ch["parts"]; F, T, lab = fit["F"].astype(float), fit["tri"], Z["lab"]; col = np.clip(pc["col"], 0, 1); area = pc["area"]; L = np.linalg.norm; C = F[T].mean(1)
slug = lambda s: re.sub(r"\W+", "-", s.lower()).strip("-"); names = [str(x) for x in fit["names"]]; J = {n: fit["M"][i, :3, 3] for i, n in enumerate(names)}; nz_ = lambda v: v / max(L(v), 1e-12)
PD = d + "/pieces"; os.makedirs(PD, exist_ok=True)
def scene(size=640):
    S = bpy.context.scene; [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]; S.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"; S.render.resolution_x = S.render.resolution_y = size; S.view_settings.view_transform = "Standard"; S.view_settings.exposure = .15; w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.42, .41, .40, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .8
    try: S.eevee.taa_render_samples = 24
    except Exception: pass
    return S
def aim(S, frm, mid, half, yaw=0., el=8.):
    R = frm; a, e = math.radians(yaw), math.radians(el); dr = R @ np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)]); up = R[:, 2]; r = nz_(np.cross(up, dr)); u = np.cross(dr, r); cam = bpy.data.objects.get("cam") or bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    if cam.name not in S.collection.objects: S.collection.objects.link(cam)
    cam.data.type = "ORTHO"; cam.data.ortho_scale = 2 * half; cam.data.clip_start = .01; cam.matrix_world = Matrix(np.r_[np.c_[np.stack([r, u, dr], 1), mid + dr * 3], [[0, 0, 0, 1]]]); S.camera = cam
    for n, (x, y, z, p, c) in {"key": (-.6, .7, .7, 3.2, (1, .93, .82)), "fill": (.9, .2, .5, 1.1, (.8, .88, 1))}.items():
        o = bpy.data.objects.get(n) or bpy.data.objects.new(n, bpy.data.lights.new(n, "SUN")); o.data.energy = p; o.data.color = c; o.data.angle = .15
        if o.name not in S.collection.objects: S.collection.objects.link(o)
        q = nz_(r * x + u * y + dr * z); o.matrix_world = V(q).to_track_quat("Z", "Y").to_matrix().to_4x4()
def figure(S):
    bpy.ops.import_scene.gltf(filepath=d + "/figure.glb"); f = next(o for o in bpy.context.selected_objects if o.type == "MESH"); f.name = "Figure"; f.parent = None; f.matrix_world = Matrix.Identity(4); f.data.vertices.foreach_set("co", F.ravel()); f.data.update(); return f
def shot(S, out): S.render.filepath = out; S.render.image_settings.file_format = "PNG"; bpy.ops.render.render(write_still=True)
if mode == "measure":
    _, wid = np.unique(np.round(F * 2e4).astype(np.int64), axis=0, return_inverse=True); TW = wid.ravel()[T]; nw = TW.max() + 1; todo = {}; tot = area.sum(); dom = np.array(names)[fit["W"].argmax(1)]; bs = np.where(fit["isb"])[0]
    for k, p in enumerate(parts):
        if p["kind"] not in ("hard", "held"): continue
        fs = np.where(lab == k)[0]; t = TW[fs]; q = np.arange(nw)
        for _ in range(3000):
            m = q[t].min(1); n = q.copy(); [np.minimum.at(n, t[:, c], m) for c in range(3)]; n = n[n]
            if (n == q).all(): break
            q = n
        g = q[t[:, 0]]; u = np.unique(g); ar = np.array([area[fs[g == i]].sum() for i in u]); u = u[np.argsort(-ar)]; ar = np.sort(ar)[::-1]; keep = [i for i, a in zip(u, ar) if a > .3 * ar[0] and a > .0025 * tot][:2]
        if p["kind"] == "held" or not keep: groups = [fs] if ar.sum() > .0025 * tot else []
        else:   # the small bits of a part go with the nearest big one
            cen = np.array([np.average(C[fs[g == i]], axis=0, weights=area[fs[g == i]]) for i in keep]); own = {i: int(L(cen - C[fs[g == i]].mean(0), axis=1).argmin()) for i in u}; w = np.array([own[i] for i in g]); groups = [fs[w == j] for j in range(len(keep))]
        if p["kind"] == "held" and groups:   # the hand that holds it stays: whatever lies on the arm isn't part of the thing
            fc = groups[0]; ab = np.array([any(w_ in n for w_ in ("Hand", "ForeArm")) for n in names]); av = fit["isb"] & ab[fit["W"].argmax(1)]; qd = fit["quad"]; qd = qd[av[qd].all(1)]; AB = BVHTree.FromPolygons(fit["body"].tolist(), np.r_[qd[:, [0, 1, 2]], qd[:, [0, 2, 3]]].tolist()); far = np.array([(lambda h: h[3] is None or h[3] > .025)(AB.find_nearest(V(c))) for c in C[fc]]); groups = [fc[far]] if far.sum() > 200 else []
        for j, fc in enumerate(groups):
            c0 = np.average(C[fc], axis=0, weights=area[fc]); B = fit["body"][bs]; near = np.argsort(L(B - c0, axis=1))[:200] if p["kind"] == "held" else np.unique([L(B - c, axis=1).argmin() for c in C[fc[:: max(1, len(fc) // 300)]]]); wt = fit["W"][bs[near]].sum(0); b = names[wt.argmax()]; lw = [sum(wt[i] for i, n in enumerate(names) if n.startswith(s_) and any(q_ in n for q_ in ("UpLeg", "Leg", "Foot"))) / wt.sum() for s_ in ("Left", "Right")]; b = "Hips" if min(lw) > .12 else b   # what lies on both legs belongs to the hips
            if p["kind"] == "held": b = {"left": "LeftHand"}.get(p.get("hand"), "RightHand")
            s = b[:5] if b.startswith(("Left", "Right")) else ""; s = "Left" if b.startswith("Left") else "Right" if b.startswith("Right") else ""; t_ = b[len(s):]
            b = s + "Hand" if t_.startswith("Hand") else s + "Foot" if t_.startswith("Toe") else b; t_ = b[len(s):]
            seg = {"ForeArm": (s + "Hand", s + "ForeArm"), "Arm": (s + "ForeArm", s + "Arm"), "UpLeg": (s + "Leg", s + "UpLeg"), "Leg": (s + "Foot", s + "Leg"), "Foot": (s + "Foot", s + "Leg")}.get(t_)
            if p["kind"] == "held": X = (C[fc] - c0) * np.sqrt(area[fc])[:, None]; w_, E = np.linalg.eigh(X.T @ X); z = E[:, 2] * (1 if E[2, 2] > 0 else -1); x = E[:, 1] * (1 if E[0, 1] > 0 else -1); R = np.stack([x, np.cross(z, x), z], 1); o = c0
            else:
                z = nz_(J[seg[1]] - J[seg[0]]) if seg else np.array([0, 0, 1.]); fr = np.array([0, -1., 0]); fr = nz_(fr - z * (fr @ z)); R = np.stack([np.cross(z, fr) * -1, -fr, z], 1); R[:, 0] = np.cross(R[:, 1], R[:, 2]); o = J[seg[0]] + z * ((c0 - J[seg[0]]) @ z) if seg else np.array([*((F[T[fc]].reshape(-1, 3).min(0) + F[T[fc]].reshape(-1, 3).max(0)) / 2)[:2], c0[2]])
                if not seg and t_ not in ("Head", "Neck"): bt = B[np.abs(B[:, 2] - c0[2]) < .03]; bt = bt[L(bt[:, :2] - J["Spine"][:2], axis=1) < .22]; o[:2] = (bt.min(0) + bt.max(0))[:2] / 2 if len(bt) else o[:2]
            q = ((F[T[fc]].reshape(-1, 3) - o) @ R) * 100; zl, zh = np.percentile(q[:, 2], [1, 99]); mz = (zl + zh) / 2; o = o + R[:, 2] * mz / 100; zl, zh = zl - mz, zh - mz; q[:, 2] -= mz; fv = np.arange(len(q)).reshape(-1, 3); bv = BVHTree.FromPolygons(q.tolist(), fv.tolist()); NA, NZ = 72, 32; Rt = np.full((NZ, NA), np.nan); H_, W_ = 300, 720; img = np.full((H_, W_, 3), .12); ck = col[fc] ** .45; fn = np.cross(q[1::3] - q[::3], q[2::3] - q[::3]); fn /= np.maximum(L(fn, axis=1), 1e-12)[:, None]
            def hit(a, z_): t = math.radians(a); dr = V((math.sin(t), -math.cos(t), 0)); r = bv.ray_cast(dr * 200 + V((0, 0, z_)), -dr, 200); return (None, None) if r[2] is None else (200 - r[3], r[2])
            for i, z_ in enumerate(np.linspace(zl, zh, NZ)):
                for jj in range(NA): r_, _ = hit(jj * 360 / NA, z_); Rt[i, jj] = np.nan if r_ is None else r_
            for i in range(H_):
                for jj in range(W_):
                    a = jj / W_ * 360 - 180; r_, f_ = hit(a, zh - (zh - zl) * i / (H_ - 1))
                    if r_ is not None: t = math.radians(a); n = fn[f_] * np.sign(fn[f_] @ [math.sin(t), -math.cos(t), 0] + 1e-9); img[i, jj] = np.clip(ck[f_] * (.45 + .75 * max(0, n @ [math.sin(t) * .6 - math.cos(t) * .4, -math.cos(t) * .6 - math.sin(t) * .4, .7])), 0, 1)
            cov = np.isfinite(Rt).mean(); med = np.nanmedian(Rt) if cov else 3.
            fill = Rt.copy()
            for _ in range(80):   # holes take the mean of what lies round them
                bad = np.isnan(fill)
                if not bad.any(): break
                P = np.pad(fill, ((1, 1), (0, 0)), mode="edge"); P = np.pad(P, ((0, 0), (1, 1)), mode="wrap"); nb = np.stack([P[:-2, 1:-1], P[2:, 1:-1], P[1:-1, :-2], P[1:-1, 2:]]); ok = np.isfinite(nb); mn = np.where(ok, nb, 0).sum(0) / np.maximum(ok.sum(0), 1); fill = np.where(bad & ok.any(0), mn, fill)
            fill = np.where(np.isnan(fill), med, fill)
            for _ in range(3): P = np.pad(np.pad(fill, ((1, 1), (0, 0)), mode="edge"), ((0, 0), (1, 1)), mode="wrap"); fill = (2 * P[1:-1, 1:-1] + P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:]) / 6
            nm = slug(p["name"]) + (f"-{j + 1}" if len(groups) > 1 else ""); pd = f"{PD}/{nm}"; os.makedirs(pd, exist_ok=True); q0 = q[:, :]; np.savez(pd + "/surf.npz", R=fill, zlo=zl, zhi=zh, rot=R, org=o, faces=fc, bone=b, part=k, cover=cov, lo=np.percentile(q0, 1, axis=0), hi=np.percentile(q0, 99, axis=0), angles=np.isfinite(Rt).mean(0), slices=np.array([[zz, *s_.min(0)[:2], *s_.max(0)[:2]] for zz in np.linspace(zl, zh, 16) for s_ in [q0[np.abs(q0[:, 2] - zz) < (zh - zl) / 30]] if len(s_) > 5])); im = bpy.data.images.new(nm, W_, H_); im.pixels.foreach_set(np.c_[img[::-1].reshape(-1, 3), np.ones(H_ * W_)].astype(np.float32).ravel()); im.filepath_raw = pd + "/flat-raw.png"; im.file_format = "PNG"; im.save(); todo[nm] = (R, o, q0); print(f"PIECE {nm}: on {b}, {zh - zl:.0f} cm high, radius {med:.1f} cm, covers {100 * cov:.0f}% round")
    json.dump(sorted(todo), open(PD + "/now.json", "w")); S = scene(); f = figure(S)
    for nm, (R, o, q) in todo.items(): lo, hi = np.percentile(q, [1, 99], axis=0); half = max(hi[0] - lo[0], hi[2] - lo[2]) / 200 * 1.25 + .01; md = o + R @ ((lo + hi) / 200 * [1, 1, 1]); json.dump(dict(half=half, mid=md.tolist()), open(f"{PD}/{nm}/view.json", "w")); aim(S, R, md, half, 0, 0); shot(S, f"{PD}/{nm}/front-raw.png"); aim(S, R, md, half, -32, 12); shot(S, f"{PD}/{nm}/old.png")
    print(f"PIECE measured {len(todo)} in {time.time() - T0:.0f} s")
else:
    S = scene(); f = figure(S); mats = {}
    for job in arg[2:]:
        nm, npz, out = re.match(r"([^=]+)=(.+\.npz):(.+\.png)", job).groups(); z = np.load(f"{PD}/{nm}/surf.npz"); v = json.load(open(f"{PD}/{nm}/view.json")); R, o = z["rot"], z["org"]; p = np.load(npz); from tuck import tuck, anchored; bv_ = BVHTree.FromPolygons(F.tolist(), T.tolist()); keep_, lost_ = anchored(p['V'], p['T'], lambda x: np.array([bv_.find_nearest(V(q))[3] * 100 for q in o + x @ R.T / 100]))
        if lost_ and keep_.any(): p = {k_: p[k_] for k_ in p.files}; p['T'], p['M'] = p['T'][keep_], p['M'][keep_]; np.savez(npz, **p); print(f'PIECE {nm}: {lost_} shapes that hung in the air taken out')
        F2 = tuck(F, T, z, str(parts[int(z["part"])]["kind"])); f.data.vertices.foreach_set("co", F2.ravel()); f.data.update(); m = bpy.data.meshes.new(nm); m.from_pydata((o + p["V"] @ R.T / 100).tolist(), [], p["T"].tolist()); ob = bpy.data.objects.new(nm, m); S.collection.objects.link(ob)
        for mn, pr in zip(p["mats"], p["props"]): k = bpy.data.materials.new(str(mn)); k.use_nodes = True; b = k.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*pr[:3], 1); b.inputs["Metallic"].default_value = pr[3]; b.inputs["Roughness"].default_value = pr[4]; m.materials.append(k)
        m.polygons.foreach_set("material_index", p["M"].astype(np.int32)); m.validate(); m.shade_auto_smooth() if hasattr(m, "shade_auto_smooth") else m.shade_smooth(); aim(S, R, np.array(v["mid"]), v["half"], -32, 12); shot(S, out); aim(S, R, np.array(v["mid"]), v["half"], 0, 0); shot(S, out.replace(".png", "-front.png")); bpy.data.objects.remove(ob)
    print(f"PIECE shot {len(arg) - 2} in {time.time() - T0:.0f} s")
