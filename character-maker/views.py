"""Flat (orthographic) views of a figure, with the scale written down so that a pixel is a place in space.
blender -b --factory-startup --python views.py -- FIGURE.glb OUTDIR HEIGHT_M [SIZE]"""
import bpy, sys, json, numpy as np, mathutils
a = sys.argv[sys.argv.index("--") + 1:]; fig, out, H = a[0], a[1], float(a[2]); PX = int(a[3]) if len(a) > 3 else 1000
S = bpy.context.scene; [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]
bpy.ops.import_scene.gltf(filepath=fig); obs = [o for o in bpy.context.selected_objects if o.type == "MESH"]; P = []
for o in obs: x = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", x); M = np.array(o.matrix_world); P.append(x.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
P = np.concatenate(P); lo, hi = P.min(0), P.max(0); k = H / (hi[2] - lo[2]); c = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]
# figure space: feet at 0, centred, metres, facing -Y
T = mathutils.Matrix.Scale(k, 4) @ mathutils.Matrix.Translation([-v for v in c])
for o in obs: o.matrix_world = T @ o.matrix_world
span = k * max(hi[2] - lo[2], hi[0] - lo[0], hi[1] - lo[1]) * 1.06; C = mathutils.Vector((0, 0, H / 2))
S.render.engine = "BLENDER_WORKBENCH"; S.display.shading.light = "STUDIO"; S.display.shading.color_type = "TEXTURE"; S.render.resolution_x = S.render.resolution_y = PX; S.view_settings.view_transform = "Standard"
S.world = S.world or bpy.data.worlds.new("w"); S.world.color = (.35, .35, .35)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); S.collection.objects.link(cam); cam.data.type = "ORTHO"; cam.data.ortho_scale = span; S.camera = cam; V = {}
for n, d in {"front": (0, -1, 0), "back": (0, 1, 0), "left": (1, 0, 0), "right": (-1, 0, 0)}.items():
    D = mathutils.Vector(d); U = mathutils.Vector((0, 0, 1)); R = U.cross(D); cam.matrix_world = mathutils.Matrix.Translation(C + D * 6) @ mathutils.Matrix((R, U, D)).transposed().to_4x4()
    S.render.filepath = f"{out}/{n}.png"; bpy.ops.render.render(write_still=True); V[n] = dict(right=list(R), toward=list(D))
json.dump(dict(height=H, scale=k, centre=[float(x) for x in c], span=span, px=PX, mid=H / 2, views=V), open(f"{out}/views.json", "w"), indent=1); print("VIEWS", fig, "span", round(span, 3))
