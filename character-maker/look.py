"""What Qwen4 decides by looking: the character file (character.json) and the joints (joints.json)."""
import json, sys, numpy as np, pathlib, time
from PIL import Image, ImageDraw, ImageFont
from concurrent.futures import ThreadPoolExecutor
import llm
FONT = "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"; VIEWS = ("front", "back", "left", "right")
KINDS = {"skin": "bare skin, including the face", "tight": "clothes, wraps or boots that hug the body and move with it", "cloth": "loose cloth that hangs and can swing: skirt, cloak, cape, veil, sash, loose sleeve", "hair": "hair or beard", "hard": "armour, jewellery, belts, bags, masks, helmets: things that keep their shape", "held": "a thing held in a hand"}
SKINS = ["young_caucasian_female", "young_caucasian_male", "young_african_female", "young_african_male", "young_asian_female", "young_asian_male", "middleage_caucasian_female", "middleage_caucasian_male", "middleage_african_female", "middleage_african_male", "middleage_asian_female", "middleage_asian_male", "old_caucasian_female", "old_caucasian_male"]

def bright(p):
    a = np.asarray(Image.open(p).convert("RGB")) / 255.; return Image.fromarray((np.clip(a ** .62 * 1.05, 0, 1) * 255).astype(np.uint8))
def sheet(d, size=700):
    im = Image.new("RGB", (size * 4, size + 26), "white"); g = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 18)
    for i, v in enumerate(VIEWS): im.paste(bright(f"{d}/{v}.png").resize((size, size)), (i * size, 26)); g.text((i * size + 8, 3), {"left": "figure's left side", "right": "figure's right side"}.get(v, v), fill="black", font=f)
    im.save(f"{d}/sheet.png"); return f"{d}/sheet.png"
def ruler(d, v):
    im = bright(f"{d}/{v}.png"); g = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 15)
    for k in range(50, 1000, 50): m = k % 100 == 0; g.line([(k, 0), (k, 999)], fill=(255, 255, 0) if m else (150, 150, 60)); g.line([(0, k), (999, k)], fill=(0, 255, 255) if m else (60, 150, 150))
    for k in range(100, 1000, 100): g.text((k + 2, 2), str(k), fill=(255, 255, 0), font=f); g.text((2, k + 1), str(k), fill=(0, 255, 255), font=f)
    im.save(f"{d}/{v}-ruler.png"); return f"{d}/{v}-ruler.png"

def describe(d, picture):
    im = Image.open(picture).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); bg = bg.convert("RGB"); bg.thumbnail((1400, 1400)); bg.save(f"{d}/picture.png")
    num = lambda a, k, lo, hi: [] if isinstance(a.get(k), (int, float)) and lo <= a[k] <= hi else [f"{k} must be a number from {lo} to {hi}"]
    def check(a):
        if not isinstance(a, dict): return ["it must be one JSON object"]
        b = a.get("body", {}); e = num(a, "height_m", .9, 2.4) + [x for k in ("gender", "age", "muscle", "weight", "proportions") for x in num(b, k, 0, 1)]
        if b.get("skin") not in SKINS: e.append("body.skin must be one of the listed names")
        if sorted(b.get("race", {})) != ["african", "asian", "caucasian"]: e.append("body.race needs african, asian and caucasian")
        P = a.get("parts") or []; names = [p.get("name") for p in P]
        if not 3 <= len(P) <= 16: e.append("parts must have 3 to 16 entries")
        if len(set(names)) != len(names): e.append("part names must be different")
        for p in P:
            if p.get("kind") not in KINDS: e.append(f"part {p.get('name')}: kind must be one of {', '.join(KINDS)}")
            if p.get("kind") == "cloth" and p.get("hangs_from") not in ("head", "shoulders", "chest", "waist", "hips", "arms"): e.append(f"part {p.get('name')}: cloth needs hangs_from: head, shoulders, chest, waist, hips or arms")
            if p.get("kind") == "held" and p.get("hand") not in ("left", "right", "both"): e.append(f"part {p.get('name')}: a held thing needs hand: left, right or both")
            if not p.get("where"): e.append(f"part {p.get('name')}: say where it is")
        return e
    q = f"""The first picture is the original picture of a character. The second shows a rough 3D figure made from it, from four sides.
Write the character file as JSON:
{{"name": "two or three words", "summary": "one sentence", "height_m": real height of the person without headdress,
 "body": {{"gender": 0 female .. 1 male, "age": 0 baby, 0.5 young adult, 0.75 middle aged, 1 old, "muscle": 0..1, "weight": 0..1 (0.5 normal), "proportions": 0..1 (0.5 normal), "race": {{"african": .., "asian": .., "caucasian": ..}} adding up to 1, "skin": one of {json.dumps(SKINS)}}},
 "parts": [{{"name": "short name", "kind": "...", "where": "where on the body, in a few words", "colour": "main colour in words", "hangs_from": only for cloth, "hand": only for held}}]}}
kinds: {"; ".join(f"{k} = {v}" for k, v in KINDS.items())}.
hangs_from is the highest place where that cloth is fixed to the body: head, shoulders, chest, waist, hips or arms. hand is the figure's OWN left or right hand, or both.
List every visible part, 3 to 16 of them, the biggest first. Put things that look alike and sit in the same place in one part. Always include the skin that shows. JSON only."""
    a = llm.ask_json([llm.img(f"{d}/picture.png"), llm.img(sheet(d)), q], check=check, think=True, tag="character"); json.dump(a, open(f"{d}/character.json", "w"), indent=1); return a

J = ("shoulder", "elbow", "wrist", "hip", "knee", "ankle")
def joints(d, ch, rounds=3):
    W = json.load(open(f"{d}/views.json")); keys = ["neck", "head_centre"] + [f"{s}_{j}" for j in J for s in ("left", "right")]; rng = np.random.default_rng(0)
    def one(a):
        v, r = a; side = v in ("left", "right"); ks = keys if not side else ["neck", "head_centre"] + [f"{s}_{j}" for j in J for s in ("near", "far")]
        who = "'near' is the limb nearer to you, 'far' the one behind it." if side else "'left' means the one further LEFT IN THE PICTURE, 'right' the one further right in the picture."
        q = f"""This is a 3D figure ({ch['summary']}) seen from {"its own " + v + " side" if side else "the " + v}. Find the centre of each joint inside the body. neck = base of the neck, between the shoulders; head_centre = middle of the skull, not counting hats. {who} Look closely at where each limb really bends; if clothes or other parts hide a joint, work out where it must be from the limbs you can see and from normal human proportions. The picture has a ruler: yellow vertical lines are x, cyan horizontal lines are y, every 50, from 0 to 1000. Answer with one JSON object, each value [x, y], with exactly these keys: {", ".join(ks)}."""
        a = llm.ask_json([llm.img(ruler(d, v) if r == 0 else f"{d}/{v}-ruler.png"), q], check=lambda a: [f"missing or wrong: {k}" for k in ks if not (isinstance(a, dict) and isinstance(a.get(k), list) and len(a[k]) == 2)], think=True, temperature=None if r == 0 else .7, tag=f"joints-{v}-{r}"); return v, {k: np.array(a[k], float) for k in ks}
    for v in VIEWS: ruler(d, v)
    with ThreadPoolExecutor(4) as ex: R = list(ex.map(one, [(v, r) for r in range(rounds) for v in VIEWS]))
    S, mid = W["span"], W["mid"]; X, Y, Z = ({} for _ in range(3)); z = lambda p: mid + (500 - p[1]) * S / 1000; u = lambda p: (p[0] - 500) * S / 1000
    for v, a in R:
        for k, p in a.items():
            s, _, j = k.partition("_")
            if v == "front": n = {"left": "right_", "right": "left_"}.get(s, "") + j if s in ("left", "right") else k; X.setdefault(n, []).append(u(p))
            elif v == "back": n = k; X.setdefault(n, []).append(-u(p))
            else: n = {"near": v + "_", "far": ("right" if v == "left" else "left") + "_"}.get(s, "") + j if s in ("near", "far") else k; Y.setdefault(n, []).append(u(p) * (1 if v == "left" else -1))
            # a far limb is a guess: it counts half for the height
            Z.setdefault(n, []).extend([z(p)] * (1 if s == "far" else 2))
    out = {n: [float(np.median(X[n])), float(np.median(Y[n])), float(np.median(Z[n]))] for n in X}; spread = {n: [round(100 * float(np.std(q[n])), 1) for q in (X, Y, Z)] for n in X}
    json.dump(dict(joints=out, spread_cm=spread), open(f"{d}/joints.json", "w"), indent=1); return out, spread
if __name__ == "__main__":
    d, pic = sys.argv[1:3]; llm.LOG = f"{d}/qwen"; t = time.time(); ch = describe(d, pic); print(json.dumps(ch, indent=1)[:3500]); print("LOOK character", round(time.time() - t), "s"); t = time.time(); o, s = joints(d, ch); print("LOOK joints", round(time.time() - t), "s, largest spread cm", max(max(x) for x in s.values()))
