"""Thumbnail options in the card style: one scene from scenes.json's vocabulary, fully revealed over a still.

Usage: thumbs.py <work> <out_dir>    reads <work>/thumbs.json:
  [{"name": "a", "frame": 44.2, "scene": {...a headline / strike / cta scene, times can be 0...}}, ...]
"frame" is a time in cut_raw.mov (unzoomed cut). Writes <out_dir>/thumbnail <name>.png and <work>/thumbs.jpg.
Keep text between y 250 and 690: Instagram crops the cover to 3:4.
"""
import json, os, subprocess, sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from editor_platform import find_tool
import cards

work, out_dir = sys.argv[1], sys.argv[2]
FF = find_tool("ffmpeg")
opts = json.load(open(os.path.join(work, "thumbs.json"), encoding="utf-8"))
made = []
for o in opts:
    fp = os.path.join(work, f"thumb_bg_{o['name']}.png")
    src = os.path.join(work, "cut_raw.mov") if os.path.exists(os.path.join(work, "cut_raw.mov")) else os.path.join(work, "cut.mov")
    subprocess.run([FF, "-v", "error", "-y", "-ss", str(o["frame"]), "-i", src, "-frames:v", "1", fp], check=True)
    sc = json.loads(json.dumps(o["scene"]))
    sc.setdefault("t0", 0); sc["t1"] = 1e9
    eng = cards.Engine([sc])
    bg = Image.open(fp).convert("RGBA"); eng.frame(1e6, bg)
    dst = os.path.join(out_dir, f"thumbnail {o['name']}.png"); bg.convert("RGB").save(dst); made.append(dst)
sheet = Image.new("RGB", (360 * len(made) + 20 * (len(made) - 1), 640), "white")
for k, p in enumerate(made): sheet.paste(Image.open(p).resize((360, 640)), (k * 380, 0))
sheet.save(os.path.join(work, "thumbs.jpg"))
print("\n".join(made))
