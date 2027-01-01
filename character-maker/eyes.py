"""Where are the eyes? Qwen4 marks them on the picture, or on the front of the 3D face when the picture doesn't show both -> eyes.json, eyes.png to look at.
pytools/bin/python eyes.py CHARDIR (after camera.py)"""
import sys, json, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from concurrent.futures import ThreadPoolExecutor
from camera import Figure, picture, project, render
from paint import face_match, FACE
import llm
N = 1000; FONT = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", 17); K = ("corner_left", "corner_right", "iris_centre"); ALL = "corner_left, upper, corner_right, lower"
def crop(im, b, grid=True):
    a = im.crop([round(v) for v in b]).resize((N, N), Image.LANCZOS); g = ImageDraw.Draw(a)
    for k in range(100, N, 100) if grid else (): g.line([(k, 0), (k, 12)], fill="yellow", width=2); g.line([(0, k), (12, k)], fill="cyan", width=2); g.text((k - 14, 13), str(k), fill="yellow", font=FONT); g.text((14, k - 9), str(k), fill="cyan", font=FONT)
    return a
def outline(r): return [tuple(p) for p in [r["corner_left"], *r["upper"], r["corner_right"], *r["lower"][::-1], r["corner_left"]]]
def draw(a, r, t=lambda p: p, s=1.):
    g = ImageDraw.Draw(a); g.line([t(p) for p in outline(r)], fill="lime", width=3); u, v = t(r["iris_centre"]); q = r["iris_radius"] * s; g.ellipse([u - q, v - q, u + q, v + q], outline="cyan", width=3); return a
def bad(a):
    if not isinstance(a, dict): return ["it must be one JSON object"]
    e = [x + " must be [x, y]" for x in K if not (isinstance(a.get(x), list) and len(a[x]) == 2)] + [x + " is missing" for x in ("iris_radius", "iris_colour", "white_colour") if x not in a] + [x + " needs 5 points" for x in ("upper", "lower") if not (isinstance(a.get(x), list) and len(a[x]) == 5 and all(len(p) == 2 for p in a[x]))]
    if e: return e
    for x in ("upper", "lower"): a[x] = sorted(a[x])
    l, r = a["corner_left"], a["corner_right"]
    if r[0] - l[0] < 20: return ["corner_right must lie to the right of corner_left"]
    at = lambda p: l[1] + (r[1] - l[1]) * (p[0] - l[0]) / (r[0] - l[0]); e = [f"the upper lid point {p} lies below the lower lid point {q}" for p, q in zip(a["upper"], a["lower"]) if p[1] - at(p) >= q[1] - at(q)]; return e + [f"{x} point {p} lies outside the corners" for x in ("upper", "lower") for p in a[x] if not l[0] - 15 <= p[0] <= r[0] + 15]
def boxes(d, im, box, what, tag):
    """three looks at once; a thing counts when two of them put it in the same place"""
    p = f"{d}/eyes-ask-{tag}.png"; crop(im, box).save(p)
    q = f'This is part of a picture of a character, 1000 x 1000 pixels (x to the right, y down; the ticks help). {what} Answer with JSON: {{"found": [[x0, y0, x1, y1], ...]}}, an empty list if there is none.'
    def rects(a):   # it answers in the form asked for or in its own ("bbox_2d"), so any four numbers that make a box count
        if isinstance(a, dict): v = list(a.values()); return rects(v[:4]) if len(v) >= 4 and all(isinstance(x, (int, float)) for x in v[:4]) else [r for x in v for r in rects(x)]
        if isinstance(a, list): return ([a] if a[2] - a[0] > 8 and a[3] > a[1] else []) if len(a) == 4 and all(isinstance(x, (int, float)) for x in a) else [r for x in a for r in rects(x)]
        return []
    ck = lambda a: [] if rects(a) or a in ([], {"found": []}, [{"found": []}]) else ['it must be {"found": [[x0, y0, x1, y1], ...]}']
    def look_(_):
        try: return rects(llm.ask_json([llm.img(p), q], ck, tag=tag, max_tokens=16000))
        except (SystemExit, RuntimeError) as e: print("EYES one look failed:", str(e)[:120]); return None
    with ThreadPoolExecutor(3) as ex: L = list(ex.map(look_, range(3)))
    if all(a is None for a in L): raise SystemExit(f"EYES no answer about {tag} could be used")
    L = [a or [] for a in L]
    F = []
    for b in [b for a in L for b in a]:
        for f in F:
            if np.hypot(b[0] + b[2] - f[0][0] - f[0][2], b[1] + b[3] - f[0][1] - f[0][3]) / 2 < .6 * (f[0][2] - f[0][0]): f.append(b); break
        else: F.append([b])
    s = (box[2] - box[0]) / N; return sorted([(np.median(f, 0) * s + [box[0], box[1]] * 2).tolist() for f in sorted(F, key=len)[::-1][:2] if len(f) > 1])
def square(b, k): w = max(b[2] - b[0], b[3] - b[1]) * k; x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2; return [x - w / 2, y - w / 2, x + w / 2, y + w / 2]
def one(d, im, b, tag):
    w = (b[2] - b[0]) * 2.6; x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2; B = [x - w / 2, y - w / 2, x + w / 2, y + w / 2]; kk = w / N; p = f"{d}/eyes-ask-{tag}.png"; q = f"{d}/eyes-drawn-{tag}.png"; crop(im, B).save(p)
    r = llm.ask_json([llm.img(p), 'This is one eye of a character, enlarged to 1000 x 1000 pixels (x to the right, y down; the ticks help). Give these points as [x, y]: corner_left and corner_right (the two corners where the lids meet), upper (5 points on the edge of the upper lid, where the eyeball begins, evenly spaced from corner_left to corner_right, without the corners), lower (the same on the lower lid), iris_centre, and iris_radius in pixels (to the outer edge of the coloured ring, also where a lid covers it), and iris_colour and white_colour as "#rrggbb". Answer with one JSON object with exactly those keys.'], bad, tag="eye", max_tokens=16000)
    for _ in range(2):   # it sees what it drew and puts it right
        draw(crop(im, B), r).save(q); r = llm.ask_json([llm.img(p), llm.img(q), 'The first picture is one eye of a character, 1000 x 1000 pixels. In the second the outline of the open eye was drawn in green and the edge of the iris in cyan, from these numbers:\n' + json.dumps(r) + '\nThe green line must run exactly along the edge of the lids: everything of the eyeball (white and iris) inside, no skin inside. Compare them and answer with the corrected JSON, the same keys.'], bad, tag="eye-fix", max_tokens=16000)
    draw(crop(im, B), r).save(q); ok = llm.ask_json([llm.img(p), llm.img(q), 'The first picture should show one eye of a character; in the second the open eye was outlined in green and its iris in cyan. Is it an eye whose eyeball can be seen, and does the green outline fit it well enough to place a new eye there? Answer with JSON: {"eye": true or false, "fits": true or false}.'], lambda a: [] if isinstance(a, dict) and {"eye", "fits"} <= set(a) else ["both keys are needed"], tag="eye-ok", max_tokens=16000)
    t = lambda p: [B[0] + p[0] * kk, B[1] + p[1] * kk]; o = {x: t(r[x]) for x in K}; o.update({x: [t(p) for p in r[x]] for x in ("upper", "lower")}, iris_radius=r["iris_radius"] * kk, iris_colour=r["iris_colour"], white_colour=r["white_colour"]); return o if ok["eye"] is True and ok["fits"] is True else None
def find(d, im, head, tag):
    f = boxes(d, im, head, "Mark the face: from the eyebrows to the chin, without hair or hood. A mask or visor that covers the face is not a face.", tag + "-face")
    if not f: return [], 0
    b = boxes(d, im, square(f[0], 1.25), "Mark each eye whose eyeball can be seen: the box round the open eye itself, from corner to corner and lid to lid, without the eyebrow. Leave out an eye that is covered, closed, or only a dark hole in a mask.", tag + "-eyes")
    with ThreadPoolExecutor(2) as ex: r = list(ex.map(lambda i: one(d, im, b[i], f"{tag}-{i}"), range(len(b))))
    return [e for e in r if e], len(b)
def main(d):
    llm.LOG = d + "/qwen"; fig = Figure(d); rgb, m = picture(d); c = np.load(f"{d}/camera.npz")["head"]; n = [str(x) for x in fig.fit["names"]]; h = fig.fit["M"][n.index("Head"), :3, 3]; A = np.array([h, [h[0], h[1], fig.H]])
    def head(c): x, y, _ = project(c, A, fig.H); s = abs(y[0] - y[1]) * 1.25; return [x.mean() - s / 2, y.mean() - s / 2, x.mean() + s / 2, y.mean() + s / 2]
    z = np.load(f"{d}/labels.npz"); face = face_match(fig, rgb, m, c, z["lab"], z["kinds"]); print(f"EYES {100 * face:.0f}% of the 3D face matches the picture"); im = Image.fromarray((np.clip(rgb * m[..., None] + .5 * (1 - m[..., None]), 0, 1) * 255).astype(np.uint8)); E, seen = find(d, im, head(c), "picture") if face >= FACE else ([], 0); view = "picture"; cam = c; print(f"EYES the picture shows {seen}, {len(E)} outlined well")
    if len(E) < 2 or face < FACE:
        S = 1400; cf = np.array([0, 0, 0, .25, S / (1.3 * (fig.H - h[2])), 0, 0.]); x, y, _ = project(cf, A, fig.H); cf[5] = S / 2 - x.mean(); cf[6] = S / 2 - y.mean(); r, _, ti, _ = render(fig, cf, S, S); g = np.where(ti[..., None] >= 0, np.clip(r, 0, 1) ** .8, .5); im2 = Image.fromarray((g * 255).astype(np.uint8)); E2, s2 = find(d, im2, [0, 0, S, S], "front"); print(f"EYES the front of the 3D face shows {s2}, {len(E2)} outlined well")
        if len(E2) > len(E) or face < FACE:
            if E:   # colours from the picture all the same
                for e in E2: e.update(iris_colour=E[0]["iris_colour"], white_colour=E[0]["white_colour"])
            E, view, cam, im = E2, "front", cf, im2
    json.dump(dict(face=face, eyes=E, view=view, camera=cam.tolist(), size=im.size), open(f"{d}/eyes.json", "w"), indent=1); T = []
    for e in E:
        b = [*np.min(outline(e), 0), *np.max(outline(e), 0)]; B = square(b, 2); T.append(draw(crop(im, B, False), e, lambda p: ((p[0] - B[0]) * N / (B[2] - B[0]), (p[1] - B[1]) * N / (B[2] - B[0])), N / (B[2] - B[0])).resize((500, 500)))
    if T: o = Image.new("RGB", (500 * len(T), 500)); [o.paste(t, (500 * i, 0)) for i, t in enumerate(T)]; o.save(f"{d}/eyes.png")
    print(f"EYES {len(E)} on the {view}:", [(e["iris_colour"], round(float(e["iris_radius"]), 1)) for e in E])
main(sys.argv[1])
