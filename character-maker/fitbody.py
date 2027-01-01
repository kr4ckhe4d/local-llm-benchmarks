"""A real body with a skeleton, posed and shaped to sit inside the figure. blender -b --python fitbody.py -- CHARDIR FIGURE.glb
character.json gives the build, joints.json the pose; the figure's surface does the rest. Writes body.blend and fit.npz (metres, feet at 0, facing -Y)."""
import bpy, numpy as np, mathutils, json, os, sys, time
from mathutils.bvhtree import BVHTree
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService
from bl_ext.user_default.mpfb.services.locationservice import LocationService
t0 = time.time(); d, fig = sys.argv[sys.argv.index("--") + 1:][:2]; ch = json.load(open(d + "/character.json")); VW = json.load(open(d + "/views.json")); JT = json.load(open(d + "/joints.json")); JP = {k: np.array(v) for k, v in JT["joints"].items()}; pre = "mixamorig:"
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
B = ch["body"]; mac = TargetService.get_default_macro_info_dict(); mac.update(gender=B["gender"], age=B["age"], muscle=B["muscle"], weight=B["weight"], proportions=B["proportions"], height=float(np.clip((ch["height_m"] - 1.35) / .75, .1, .9))); mac["race"] = {k: float(v) for k, v in B["race"].items()}
b = HumanService.create_human(macro_detail_dict=mac); b.name = "Body"; HumanService.set_character_skin(os.path.join(LocationService.get_user_data("skins"), B["skin"], B["skin"] + ".mhmat"), b, skin_type="MAKESKIN"); r = HumanService.add_builtin_rig(b, "mixamo"); r.name = "Skeleton"; bpy.context.view_layer.update()
N = len(b.data.vertices); me = b.data; co = np.empty(N * 3); base = np.empty(N * 3)
if me.shape_keys:
    K = me.shape_keys.key_blocks; K[0].data.foreach_get("co", base); co = base.copy()
    for k in K[1:]:
        if not k.mute and k.value: x = np.empty(N * 3); k.data.foreach_get("co", x); co += k.value * (x - base)
else: me.vertices.foreach_get("co", co)
mw = np.array(b.matrix_world); co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
bones = list(r.data.bones); ix = {x.name: i for i, x in enumerate(bones)}; names = [x.name[len(pre):] for x in bones]; nb = len(bones); W = np.zeros((N, nb)); bg = b.vertex_groups["body"].index; isb = np.zeros(N, bool); gn = {g.index: ix[g.name] for g in b.vertex_groups if g.name in ix}
for v in me.vertices:
    for g in v.groups:
        if g.group in gn: W[v.index, gn[g.group]] = g.weight
        if g.group == bg: isb[v.index] = True
W /= np.maximum(W.sum(1, keepdims=True), 1e-9); AW = np.array(r.matrix_world); rest = np.array([AW @ np.array(x.matrix_local) for x in bones]); ri = np.linalg.inv(rest); par = [ix[x.parent.name] if x.parent else -1 for x in bones]; I = lambda n: ix[pre + n]; RP = rest[:, :3, 3]; RR = rest[:, :3, :3] / np.linalg.norm(rest[:, :3, :3], axis=1, keepdims=True)
# ---- size: the figure is brought to the body's own size, measured along spine and legs
L = np.linalg.norm; J3 = {"shoulder": "Arm", "elbow": "ForeArm", "wrist": "Hand", "hip": "UpLeg", "knee": "Leg", "ankle": "Foot"}; bj = lambda s, j: RP[I(s.capitalize() + J3[j])]; jp = lambda s, j: JP[f"{s}_{j}"]
def chain(P, neck): mid = (P("left", "hip") + P("right", "hip")) / 2; return L(neck - mid) + np.mean([L(P(s, "hip") - P(s, "knee")) + L(P(s, "knee") - P(s, "ankle")) for s in ("left", "right")])
def arms(P): return np.mean([L(P(s, "shoulder") - P(s, "elbow")) + L(P(s, "elbow") - P(s, "wrist")) for s in ("left", "right")])
q1 = chain(bj, RP[I("Neck")]) / chain(jp, JP["neck"]); q2 = arms(bj) / arms(jp); k = q1 ** .5 * q2 ** .5 * float(os.environ.get('SIZE', 1)); OUT = os.environ.get('OUT', d); JP = {n: v * k for n, v in JP.items()}; print(f"BODY size from legs and spine {q1:.3f}, from arms {q2:.3f}")
bpy.ops.import_scene.gltf(filepath=fig); f = next(o for o in bpy.context.selected_objects if o.type == "MESH"); f.name = "Figure"; fm = np.array(f.matrix_world); F = np.empty(len(f.data.vertices) * 3); f.data.vertices.foreach_get("co", F); F = F.reshape(-1, 3) @ fm[:3, :3].T + fm[:3, 3]; F = (F - VW["centre"]) * VW["scale"] * k
tri = np.empty(len(f.data.polygons) * 3, int); f.data.polygons.foreach_get("vertices", tri); tri = tri.reshape(-1, 3); bvh = BVHTree.FromPolygons(F.tolist(), tri.tolist()); SG = 1 if np.einsum("ij,ij->i", F[tri[:, 0]], np.cross(F[tri[:, 1]], F[tri[:, 2]])).sum() > 0 else -1
# ---- ankles from slices through the figure: two feet are two islands, whatever Qwen4 made of the depth
cen = F[tri].mean(1); zs = JP["left_ankle"][2] * .25 + JP["right_ankle"][2] * .25 + .05 * k
for zc in (zs, zs * .7, zs * 1.3):
    q = cen[np.abs(cen[:, 2] - zc) < .012][:, :2]; cell = np.unique(np.round(q / .015).astype(int), axis=0); left_ = {tuple(c) for c in cell}; isl = []
    while left_:
        st = [left_.pop()]; g_ = []
        while st: c = st.pop(); g_.append(c); [(left_.discard(e), st.append(e)) for e in [(c[0] + i, c[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)] if e in left_]
        isl.append(np.array(g_) * .015)
    isl = sorted([g_ for g_ in isl if len(g_) > 10], key=len)[-4:]
    if len(isl) < 2: continue
    c = [(g_.min(0) + g_.max(0)) / 2 for g_ in isl]; best = min(((np.linalg.norm((c[i] - JP["left_ankle"][:2]) * [1, .35]) + np.linalg.norm((c[j] - JP["right_ankle"][:2]) * [1, .35]), i, j) for i in range(len(c)) for j in range(len(c)) if i != j))
    if best[0] < .35: print("BODY ankles from a slice, moved cm", [(100 * (c[best[n_]] - JP[s_ + "_ankle"][:2])).round(0).tolist() for n_, s_ in ((1, "left"), (2, "right"))]); JP["left_ankle"][:2], JP["right_ankle"][:2] = c[best[1]], c[best[2]]; SL = True; break
else: SL = False
# ---- first pose: every bone aimed at its next joint, elbows and knees bending the way they can
nz = lambda v: v / max(L(v), 1e-9)
def fr(y, h): y = nz(y); h = nz(h - y * (h @ y)); return np.stack([y, h, np.cross(y, h)], 1)
def small(a, c):
    a, c = nz(a), nz(c); v = np.cross(a, c); w = a @ c
    if w < -.9999: return np.diag([-1., -1., 1.])
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K + K @ K / (1 + w)
# the hips Qwen4 marks are too wide or too narrow; their middle and direction are kept, the width is the body's
mid = (JP["left_hip"] + JP["right_hip"]) / 2; spine = nz(JP["neck"] - mid); hv = JP["left_hip"] - JP["right_hip"]; sv = JP["left_shoulder"] - JP["right_shoulder"]; rx = lambda a, c: bj("left", a) - bj("right", a)
hv = nz(hv * [1, .5, .3]); GH = fr(spine * .7 + np.array([0, 0, .3]), hv) @ fr(np.array([0, 0, 1.]), np.array([1., 0, 0])).T; GS = fr(spine, nz(sv)) @ fr(np.array([0, 0, 1.]), np.array([1., 0, 0])).T
Gb = [None] * nb
def setb(i, M): Gb[i] = M
for i, n in enumerate(names):
    s = "left" if n.startswith("Left") else "right" if n.startswith("Right") else ""; t = n[len(s):] if s else n; P = Gb[par[i]] if par[i] >= 0 else np.eye(3)
    if n == "Hips": Gb[i] = GH
    elif n in ("Spine", "Spine1"): Gb[i] = small((GH if n == "Spine" else GS) @ [0, 0, 1.], spine) @ (GH if n == "Spine" else GS)
    elif n in ("Spine2", "Neck") or t == "Shoulder": Gb[i] = GS
    elif n == "Head": Gb[i] = GS
    elif t in ("Arm", "UpLeg"):
        a, c, e = (("shoulder", "elbow", "wrist") if t == "Arm" else ("hip", "knee", "ankle")); u, l = jp(s, c) - jp(s, a), jp(s, e) - jp(s, c); ru = bj(s, c) - bj(s, a); hr = np.array([0, 0, -1. if s == "left" else 1.]) if t == "Arm" else np.array([1., 0, 0]); h = np.cross(nz(u), nz(l)); bend = L(h); g0 = small(P @ ru, u) @ P; hp = g0 @ hr; h = nz(h) if bend > 1e-6 else hp
        w = np.clip((bend - .15) / .35, 0, 1) * (1 if t == "Arm" or h @ hp > 0 else 0); h = nz(w * h + (1 - w) * hp); Gb[i] = fr(u, h) @ fr(ru, hr).T
    elif t in ("ForeArm", "Leg"): a, c = (("elbow", "wrist") if t == "ForeArm" else ("knee", "ankle")); Gb[i] = small(P @ (bj(s, c) - bj(s, a)), jp(s, c) - jp(s, a)) @ P
    elif t == "Foot": y = GH @ [0, -1., 0]; yaw = np.arctan2(y[0], -y[1]); Gb[i] = np.array(mathutils.Matrix.Rotation(yaw, 3, "Z"))
    else: Gb[i] = P
R0 = np.array([Gb[i] @ RR[i] for i in range(nb)]); p0 = np.zeros((nb, 3))
for i in range(nb): p0[i] = (mid - Gb[i] @ ((bj("left", "hip") + bj("right", "hip")) / 2 - RP[i])) if par[i] < 0 else p0[par[i]] + Gb[par[i]] @ (RP[i] - RP[par[i]])
# ---- least squares: bone turns, lengths and thickness, pulled by the figure's surface and by the joints
free = ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head"] + [s + x for s in ("Left", "Right") for x in ("Shoulder", "Arm", "ForeArm", "Hand", "UpLeg", "Leg", "Foot")]; LEN = {"arm": ("Arm",), "fore": ("ForeArm",), "thigh": ("UpLeg",), "shin": ("Leg",), "spine": ("Spine", "Spine1", "Spine2")}; side = lambda q: q.replace("Left", "").replace("Right", "")
lenof = np.array([next((i for i, c in enumerate(LEN) if side(q) in LEN[c]), -1) for q in names]); nL = len(LEN); nR = len(free); fi = {I(x): j for j, x in enumerate(free)}; n_par = 4 + 3 * nR + 2 * nL
def rot(w):
    a = L(w)
    if a < 1e-12: return np.eye(3)
    c = w / a; K = np.array([[0, -c[2], c[1]], [c[2], 0, -c[0]], [-c[1], c[0], 0]]); return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K
off = (ri[par] @ rest)[:, :3, 3]
def fk(x):
    g = 1 + x[3]; LL = x[4 + 3 * nR:4 + 3 * nR + nL]; T = x[4 + 3 * nR + nL:]; M = np.zeros((nb, 4, 4)); M[:, 3, 3] = 1; G = [None] * nb
    for i in range(nb):
        q = par[i]; dd = rot(x[4 + 3 * fi[i]:7 + 3 * fi[i]]) if i in fi else None; pg = G[q] if q >= 0 else np.eye(3); G[i] = pg @ dd if dd is not None else pg
        Ri = G[i] @ R0[i]; l = lenof[i]; sy = g * (1 + (LL[l] if l >= 0 else 0)); sx = g * (1 + (T[l] if l >= 0 else 0)); M[i, :3, :3] = Ri * [sx, sy, sx]; M[i, :3, 3] = p0[i] + x[:3] if q < 0 else M[q, :3, :3] @ off[i] + M[q, :3, 3]
    return M
def skin(M, V, w): A = M @ ri; h = np.c_[V, np.ones(len(V))]; return np.einsum("vb,bij,vj->vi", w, A, h, optimize=True)[:, :3]
dn = np.array([side(names[i]) for i in W.argmax(1)]); tight = np.isin(dn, ["ForeArm", "Leg", "Foot", "ToeBase", "Arm"]); loose = np.isin(dn, ["Hips", "Spine", "Spine1", "Spine2", "UpLeg", "Shoulder", "Neck", "Head"]); rng = np.random.default_rng(0); pk = [rng.permutation(np.where(isb & s)[0])[:m] for s, m in ((tight, 1500), (loose, 900))]; pick = np.concatenate(pk); kind = np.r_[np.zeros(len(pk[0]), int), np.ones(len(pk[1]), int)]; V, w = co[pick], W[pick]
LM = {("Neck" if n == "neck" else n.split("_")[0].capitalize() + J3[n.split("_")[1]]): p for n, p in JP.items() if n != "head_centre"}
for s in ("left", "right"): LM[s.capitalize() + "UpLeg"] = mid + (1 if s == "left" else -1) * hv * L(bj("left", "hip") - bj("right", "hip")) / 2
li = [I(n) for n in LM]; lt = np.array(list(LM.values())); LW = np.array([.5 if "UpLeg" in n else 4. if SL and "Foot" in n else .5 if "Leg" in n else 1. for n in LM]).repeat(3)
polys = [p for p in me.polygons if all(isb[i] for i in p.vertices)]; quad = np.array([list(p.vertices)[:4] if len(p.vertices) > 3 else list(p.vertices) + [p.vertices[0]] for p in polys])
def vnormals(P):
    fn = np.cross(P[quad[:, 2]] - P[quad[:, 0]], P[quad[:, 3]] - P[quad[:, 1]]); vn = np.zeros_like(P); [np.add.at(vn, quad[:, c], fn) for c in range(4)]; return vn / np.maximum(L(vn, axis=1)[:, None], 1e-12)
x = np.zeros(n_par); reg = np.r_[[.02] * 3, .5, [.10] * (3 * nR), [.6] * nL, [1.] * nL]
for i, q in enumerate(free):
    if q in ("Spine", "Spine1", "Spine2", "LeftShoulder", "RightShoulder", "Neck", "Head"): reg[4 + 3 * i:7 + 3 * i] = .35
    if q in ("LeftHand", "RightHand"): reg[4 + 3 * i:7 + 3 * i] = .5
def near(P): h = [bvh.find_nearest(p) for p in P.tolist()]; return np.array([q[0] for q in h]), np.array([q[1] for q in h]) * SG
def partial(x, Mx, want):  # numeric slopes; bones only, skinning is linear in the bone matrices
    return [(fk(x + np.eye(n_par)[c] * 1e-4) - Mx) / 1e-4 for c in range(n_par)]
IT = 40
for it in range(IT):
    Mx = fk(x); dM = partial(x, Mx, None); Lr = Mx[li][:, :3, 3] - lt; JL = np.stack([m[li][:, :3, 3].ravel() for m in dM], 1); surf = it >= 8
    lw = 6. if not surf else max(.15, 1.2 * .88 ** (it - 8)); rb = 1 / (1 + (L(Lr, axis=1) / .08) ** 2).repeat(3) if surf else np.ones(Lr.size); A = np.diag(reg * 1.0) + lw * 30 * (JL * (LW * rb)[:, None]).T @ JL; rhs = reg * x + lw * 30 * JL.T @ (LW * rb * Lr.ravel())
    if surf:
        Ph = np.c_[V, np.ones(len(V))] @ ri.transpose(0, 2, 1); P = np.einsum("vb,bij,bvj->vi", w, Mx[:, :3], Ph, optimize=True); c, m = near(P); sd = ((P - c) * m).sum(1); dist = L(P - c, axis=1); sg = max(.018, .07 * .92 ** (it - 8)); Jm = np.stack([((np.einsum("vb,bij,bvj->vi", w, z[:, :3], Ph, optimize=True)) * m).sum(1) for z in dM], 1)
        vn = vnormals(skin(Mx, co, W))[pick]; ag = (vn * m).sum(1); wt = 1 / (1 + (dist / sg) ** 2) * np.clip((ag - .2) / .5, 0, 1); wt[kind == 1] *= np.where(sd[kind == 1] > -.006, .9, .04); tt = np.where(kind == 1, sd + .008, sd + .002); A += (Jm * wt[:, None]).T @ Jm * .35; rhs += (Jm * wt[:, None]).T @ tt * .35
        if it in (8, 20, IT - 1): out = ((sd > .002) & (ag > .2)); print(f"BODY {it}: limbs to surface {1000 * np.median(dist[kind == 0]):.0f} mm, 90% {1000 * np.quantile(dist[kind == 0], .9):.0f}; body poking out {100 * out.mean():.0f}% by {1000 * np.median(sd[out]) if out.any() else 0:.0f} mm; joints moved {1000 * L(Lr, axis=1).mean():.0f} mm")
    dx = -np.linalg.solve(A, rhs); dx *= min(1, .2 / max(np.abs(dx).max(), 1e-9)); x += dx
M = fk(x); vis = tight | loose; PA = skin(M, co, W); pi = rng.permutation(np.where(isb & vis)[0])[:3000]; c, m = near(PA[pi]); sd = ((PA[pi] - c) * m).sum(1); di = L(PA[pi] - c, axis=1); tt_ = tight[pi]; score = 1000 * (np.minimum(di[tt_], .08).mean() + np.minimum(np.maximum(sd[~tt_], 0), .08).mean() * 2 + .25 * np.minimum(di[~tt_], .12).mean()) + 60 * abs(x[4 + 3 * nR:]).mean() + 40 * abs(np.log(1 + x[3])); print(f'SCORE {score:.2f} k {k:.3f}'); print("BODY thickness", dict(zip(LEN, x[4 + 3 * nR + nL:].round(2).tolist())), "lengths", dict(zip(LEN, x[4 + 3 * nR:4 + 3 * nR + nL].round(2).tolist())), "scale", round(1 + x[3], 3), round(time.time() - t0), "s")
Pb = skin(M, co, W); np.savez(OUT + "/fit.npz", M=M, rest=rest, co=co, W=W, isb=isb, names=names, par=par, F=F, tri=tri, body=Pb, k=k, quad=quad, joints=M[:, :3, 3])
# pictures: the body inside the figure
f.data.vertices.foreach_set("co", F.ravel()); f.parent = None; f.matrix_world = mathutils.Matrix.Identity(4); f.data.update()
S = bpy.context.scene; b.hide_render = r.hide_render = True; f.color = (.6, .5, .45, .35)
for i, n in enumerate(names):   # the skeleton as sticks
    if par[i] < 0 or any(c in n for c in ("Thumb", "Index", "Middle", "Ring", "Pinky")): continue
    a, c = (mathutils.Vector(M[t_, :3, 3]) for t_ in (par[i], i)); bpy.ops.mesh.primitive_cylinder_add(radius=.012, depth=max((c - a).length, .01), location=(a + c) / 2, rotation=(c - a).to_track_quat("Z", "Y").to_euler()); bpy.context.object.color = (.1, .9, .25, 1)
S.display.shading.show_xray = True; S.display.shading.xray_alpha = .45
S.render.engine = "BLENDER_WORKBENCH"; S.display.shading.color_type = "OBJECT"; S.display.shading.light = "STUDIO"; S.render.resolution_x = S.render.resolution_y = 600; cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); S.collection.objects.link(cam); cam.data.type = "ORTHO"; cam.data.ortho_scale = VW["span"] * k; S.camera = cam; C = mathutils.Vector((0, 0, VW["mid"] * k))
for n in ("front", "left"):
    D, R = mathutils.Vector(VW["views"][n]["toward"]), mathutils.Vector(VW["views"][n]["right"]); cam.matrix_world = mathutils.Matrix.Translation(C + D * 6) @ mathutils.Matrix((R, D.cross(R), D)).transposed().to_4x4(); S.render.filepath = f"{OUT}/fit-{n}.png"; bpy.ops.render.render(write_still=True)
