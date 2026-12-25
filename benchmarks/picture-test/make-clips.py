#!/usr/bin/env python3
"""make-clips.py: the video clips of the test, into clips/, with their questions in clips.json. screen.mp4 (25 s) is a made-up screen recording; shapes-a.mp4 and shapes-b.mp4 (20 s each) show the same four
scenes with every movement the other way round, so guessing gets half of them; coast.mp4 is the first 36 s of the coast-road recording shown on the site (day turns to night). Needs ffmpeg and Pillow."""
import json, subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

D = Path(__file__).resolve().parent; O = D / "clips"; O.mkdir(exist_ok=True); FPS = 10
F = lambda z, b=False: ImageFont.truetype(f"/usr/share/fonts/noto/NotoSans-{'Bold' if b else 'Regular'}.ttf", z)  # noqa: E731


def encode(name, size, seconds, draw):
    p = subprocess.Popen(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(O / name)], stdin=subprocess.PIPE)
    for i in range(seconds * FPS):
        im = Image.new("RGB", size, "white"); draw(ImageDraw.Draw(im), i / FPS); p.stdin.write(im.tobytes())
    p.stdin.close(); assert p.wait() == 0, name


def screen(d, t):
    d.rectangle((0, 0, 1280, 56), fill="#1f3a5f"); d.text((24, 12), "Tidewatch", font=F(24, True), fill="white"); d.rectangle((0, 56, 210, 720), fill="#e8edf3")
    page = "Settings" if 15 <= t else "Boats"
    for i, n in enumerate(("Boats", "Moorings", "Settings")):
        if n == page: d.rectangle((10, 74 + i * 48, 200, 112 + i * 48), fill="white")
        d.text((26, 80 + i * 48), n, font=F(19), fill="#222")
    d.text((250, 80), page, font=F(30, True), fill="#111")
    if page == "Boats":
        for i, (a, b) in enumerate((("Heron", "Berth 12"), ("Sea Lark", "Berth 4"), ("Marigold", "Berth 27"), ("Old Tom", "Berth 9"))):
            d.line((250, 200 + i * 56, 1240, 200 + i * 56), fill="#ddd"); d.text((262, 158 + i * 56), a, font=F(20), fill="#222"); d.text((700, 158 + i * 56), b, font=F(20), fill="#555")
        d.rounded_rectangle((1110, 78, 1240, 120), 8, fill="#123a7a" if 3 <= t < 4 else "#2f6fdb"); d.text((1142, 85), "Export", font=F(20, True), fill="white")
        if 4 <= t < 9: d.text((250, 470), "Exporting 214 rows ...", font=F(22), fill="#222"); d.rectangle((250, 510, 1050, 534), outline="#888"); d.rectangle((250, 510, 250 + int(800 * (t - 4) / 5), 534), fill="#2e9e5b")
        if 9 <= t < 15:
            d.rounded_rectangle((390, 250, 950, 470), 12, fill="white", outline="#555", width=3); d.text((420, 275), "Export finished", font=F(26, True), fill="#111"); d.text((420, 330), "Saved as boats-0925.csv", font=F(22), fill="#333"); d.rounded_rectangle((830, 405, 920, 447), 8, fill="#2f6fdb"); d.text((858, 412), "OK", font=F(20, True), fill="white")
    else:
        for i, (n, on) in enumerate((("Dark mode", False), ("Email alerts", t < 18), ("Tide sounds", True))):
            y = 170 + i * 70; d.text((262, y), n, font=F(22), fill="#222"); d.rounded_rectangle((1150, y, 1210, y + 32), 16, fill="#2f6fdb" if on else "#b9bec7"); d.ellipse((1181 if on else 1153, y + 3, 1207 if on else 1179, y + 29), fill="white")
        if t >= 20: d.rectangle((210, 640, 1280, 720), fill="#c0261c"); d.text((250, 662), "Connection lost. Next try in 30 seconds.", font=F(24, True), fill="white")
    x, y = (900 - 0, 400) if t < 1 else (900 + (1170 - 900) * min(1, (t - 1) / 1.6), 400 - 300 * min(1, (t - 1) / 1.6)) if t < 9 else (870, 425) if t < 14 else (90, 195) if t < 16 else (1180, 258)
    d.polygon([(x, y), (x, y + 26), (x + 7, y + 20), (x + 18, y + 20)], fill="black", outline="white")


def shapes(back):
    def f(d, t):
        s = t % 5 / 5; s = 1 - s if back else s
        if t < 5: x = 60 + s * 840; d.ellipse((x - 55, 215, x + 55, 325), fill="#2456d6")
        elif t < 10: y = 480 - s * 420; d.polygon([(480, y - 60), (420, y + 50), (540, y + 50)], fill="#1f9d4d")
        elif t < 15: r = 25 + s * 190; d.rectangle((480 - r, 270 - r, 480 + r, 270 + r), fill="#ef7d17")
        else: k = s * 330; d.ellipse((90 + k, 220, 190 + k, 320), fill="#d62828"); d.ellipse((770 - k, 220, 870 - k, 320), fill="#7a3fc4")
    return f


encode("screen.mp4", (1280, 720), 25, screen); encode("shapes-a.mp4", (960, 540), 20, shapes(False)); encode("shapes-b.mp4", (960, 540), 20, shapes(True))
subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-t", "36", "-i", str(D.parents[1] / "site/media/coast-road-recording.webm"), "-vf", "scale=1024:-2,fps=15", "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "27", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(O / "coast.mp4")], check=True)
qs = []
def ask(clip, *items): qs.extend({"id": f"{clip}-{i + 1}", "set": "video", "clip": f"{clip}.mp4", "q": q, "a": a} for i, (q, a) in enumerate(items))
# "a": each inner list is a group of accepted wordings; a reply is right if it has one of every group. A group that starts with "!" lists wordings that must not appear.
ask("screen", ("What is the name of the file that was exported?", [["boats-0925.csv", "boats-0925"]]), ("How many rows were exported?", [["214"]]), ("Which setting is changed on the Settings page, and is it on or off after that?", [["email alerts"], ["off", "disabled"]]),
    ("What does the red bar at the end say?", [["connection lost"]]), ("Put these events in the order in which they happen and answer with the four letters only: A: the Settings page opens. B: the red bar appears. C: the Export button is clicked. D: a dialog says the file is saved.", [["cdab"]]))
for v, (lr, ud, gr, tg) in {"a": ((["right"], ["to left", "leftward", "to the left"]), (["up", "bottom to top", "to top", "to the top", "upward", "upwards"], ["down", "to bottom", "to the bottom", "downward", "downwards"]), (["grow", "grows", "larger", "bigger", "increases", "expands", "growing", "increasing"], ["shrinks", "smaller", "decreases", "shrinking", "shrink"]), (["toward", "towards", "closer", "together"], ["apart", "away"])),
                            "b": ((["left"], ["to right", "rightward", "to the right"]), (["down", "top to bottom", "to bottom", "to the bottom", "downward", "downwards"], ["up", "to top", "to the top", "upward", "upwards"]), (["shrinks", "smaller", "decreases", "shrinking", "shrink"], ["grow", "grows", "larger", "bigger", "increases", "expands", "growing"]), (["apart", "away"], ["toward", "towards", "closer", "together"]))}.items():
    ask(f"shapes-{v}", ("In which direction does the blue circle move: from left to right, or from right to left?", [lr[0], ["!", *lr[1]]]), ("In which direction does the green triangle move: up or down?", [ud[0], ["!", *ud[1]]]), ("Does the orange square get larger or smaller?", [gr[0], ["!", *gr[1]]]),
        ("At the end there are a red and a purple circle. Do they move toward each other or apart?", [tg[0], ["!", *tg[1]]]), ("Which shape appears third in the video?", [["square", "rectangle"]]))
ask("coast", ("What colour is the car?", [["red"]]), ("Does the scene change from day to night, or from night to day?", [["day to night"]]), ("What is written in the top right corner?", [["coast road"]]), ("Are the car's headlights on at the end of the video? Answer yes or no.", [["yes"]]), ("What kind of place does the car drive through: a city, a desert, or green countryside?", [["countryside", "green"]]))
(D / "clips.json").write_text(json.dumps(qs, indent=1) + "\n"); print(len(qs), "questions")
