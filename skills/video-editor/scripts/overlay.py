"""Caption + card overlay: captions plus the cards from scenes.json, as one ProRes 4444 layer (captions.mov).
Explain animation frames (explain/frames/NNNNN.png, drawn by ve build) go underneath.
Two caption styles (chunks.json "style"):
  "subtitle" (default): small white subtitle line that cuts in whole; `key` words bold, `ital` words italic.
  "karaoke": bigger Inter Bold, unspoken words dim, spoken words white, `key` words orange.

Usage: overlay.py <work> qa                 -> qa_captions.jpg (caption band, 12 lines)
       overlay.py <work> cardqa t1,t2,...   -> qa_cards.jpg (full frames with everything)
       overlay.py <work> full <frames>      -> captions.mov
Needs words_cut.json, chunks.json, cut.mov; scenes.json optional.
chunks.json: {"chunks": [[idx, ...], ...], "fix": {"idx": "display"}, "skip": [idx], "key": [idx], "ital": [idx],
              "hide": [[t0, t1]], "style": "subtitle"|"karaoke", "y": caption centre (default 1200 / 1300),
              "ys": {"line index": centre} per-line override written by facesafe.py}
"""
import json, os, subprocess, sys
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from editor_platform import FONTS, find_tool
import cards
import layout

work, mode = sys.argv[1], sys.argv[2]
L = layout.load(work)
HAS_LAYOUT = Path(work, "layout.json").is_file()
W, H = L["width"], L["height"]
FPS_STR = os.environ.get("FPS", "30")
_n, _d = (FPS_STR.split("/") + ["1"])[:2]; FPS = float(_n) / float(_d)
FF = find_tool("ffmpeg")
INTER = cards.INTER
MAXW = min(900, W - L["margin_left"] - L["margin_right"]) if HAS_LAYOUT else 900
DIM, ORANGE = 0.45, layout.rgb(L["accent"]) if HAS_LAYOUT else cards.ORANGE

words = json.load(open(os.path.join(work, "words_cut.json"), encoding="utf-8"))
cfg = json.load(open(os.path.join(work, "chunks.json"), encoding="utf-8"))
fix = {int(k): v for k, v in cfg.get("fix", {}).items()}
skip, key = set(cfg.get("skip", [])), set(cfg.get("key", []))
ital = set(cfg.get("ital", []))
KARAOKE = cfg.get("style", L["style"]) == "karaoke"
SIZE = 66 if KARAOKE else 54
CY = cfg.get("y", L["caption_y"] if HAS_LAYOUT else 1300 if KARAOKE else 1200)
YS = {int(k): v for k, v in cfg.get("ys", {}).items()}  # lines moved under the chin (facesafe.py)
hide = [tuple(r) for r in cfg.get("hide", [])]
sp = os.path.join(work, "scenes.json")
eng = cards.load(sp) if os.path.exists(sp) else None
if eng: hide += eng.hide


@lru_cache(maxsize=32)
def font(size, bold=False, it=False):
    if L["caption_font"] and (KARAOKE or not it):
        f = ImageFont.truetype(L["caption_font"], size)
        try:
            f.set_variation_by_name("Bold" if KARAOKE or bold else "Medium")
        except (OSError, ValueError):
            pass
        return f
    if KARAOKE:
        f = ImageFont.truetype(INTER, size); f.set_variation_by_name("Bold"); return f
    path = FONTS / ("NunitoSans-Italic.ttf" if it else "NunitoSans.ttf")
    f = ImageFont.truetype(path, size)
    weight = "Bold" if bold else "Medium"
    f.set_variation_by_name(weight + " Italic" if it else weight)
    return f


def build(ids, cy=CY):
    shown = [i for i in ids if i not in skip]
    txt = [fix.get(i, words[i][2]) for i in shown]
    size = SIZE
    while True:
        fs = [font(size, i in key, i in ital) for i in shown]; f = fs[0]; space = font(size).getlength(" ")
        ws = [g.getlength(t) for g, t in zip(fs, txt)]; tw = sum(ws) + space * (len(ws) - 1)
        if tw <= MAXW or size <= 48: break
        size -= 2
    asc, desc = f.getmetrics(); lh = asc + desc
    left = L["margin_left"] if HAS_LAYOUT else 0
    right = L["margin_right"] if HAS_LAYOUT else 0
    x = left + (W - left - right - tw) / 2; y = cy - lh / 2
    parts = []
    for i, t, w, g in zip(shown, txt, ws, fs):
        m = Image.new("L", (int(w) + 16, lh + 8), 0)  # +16: italic overhang
        ImageDraw.Draw(m).text((4, 4), t, font=g, fill=255)
        parts.append({"i": i, "mask": m, "x": int(x) - 4, "y": int(y) - 4})
        x += w + space
    # soft wide shadow + tight drop shadow under the whole line, so dim words stay readable on bright walls
    sh = Image.new("L", (W, lh + 120), 0); tight = Image.new("L", (W, lh + 120), 0)
    for p in parts:
        sh.paste(p["mask"], (p["x"], 56), p["mask"]); tight.paste(p["mask"], (p["x"], 59), p["mask"])
    sh = sh.filter(ImageFilter.GaussianBlur(14 if KARAOKE else 12)).point(lambda v: int(v * 0.7))
    # the thin subtitle face needs a firmer tight shadow on white walls
    tight = tight.filter(ImageFilter.GaussianBlur(3 if KARAOKE else 2)).point(lambda v: int(v * (0.5 if KARAOKE else 0.85)))
    shadow = Image.new("RGBA", sh.size, (0, 0, 0, 0)); shadow.putalpha(ImageChops.lighter(sh, tight))
    return {"parts": parts, "shadow": shadow, "sy": int(y) - 60, "t0": words[ids[0]][0], "end": words[ids[-1]][1]}


chunks = [build(c, YS.get(k, CY)) for k, c in enumerate(cfg["chunks"])
          if any(index not in skip for index in c)]
for k, c in enumerate(chunks):
    nxt = chunks[k + 1]["t0"] if k + 1 < len(chunks) else c["end"] + 0.6
    c["t1"] = min(nxt - 0.05, c["end"] + 0.6)  # never overlaps the next line's fade-in


def ease(x):
    x = min(1, max(0, x)); return 1 - (1 - x) ** 3


XFRAMES = os.path.join(work, "explain", "frames")  # animated explain cues (ve build), under cards and captions


def explain_at(t):
    path = os.path.join(XFRAMES, f"{int(round(t * FPS)):05d}.png")
    if not os.path.isfile(path): return None
    with Image.open(path) as im:
        return im.convert("RGBA")  # a fully opaque frame (a cutaway) comes as RGB


def frame(t):
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x = explain_at(t)
    if x is not None: out.alpha_composite(x if x.size == (W, H) else x.resize((W, H)))
    if eng: eng.frame(t, out)
    if any(a <= t < b for a, b in hide): return out
    for c in chunks:
        if not (c["t0"] - 0.05 <= t < c["t1"]): continue
        a = ease((t - c["t0"] + 0.05) / (0.12 if KARAOKE else 0.06)); dy = int(10 * (1 - a)) if KARAOKE else 0
        sh = c["shadow"].copy(); sh.putalpha(sh.getchannel("A").point(lambda v: int(v * a)))
        out.alpha_composite(sh, (0, c["sy"] + dy))
        for p in c["parts"]:
            if KARAOKE:
                on = ease((t - words[p["i"]][0] + 0.02) / 0.08)
                col = ORANGE if p["i"] in key and on > 0 else (255, 255, 255)
                alpha = (DIM + (1 - DIM) * on) * a
            else:
                col, alpha = (255, 255, 255), a
            layer = Image.new("RGBA", p["mask"].size, col + (0,))
            layer.putalpha(p["mask"].point(lambda v: int(v * alpha)))
            out.alpha_composite(layer, (p["x"], p["y"] + dy))
    return out


def glassed(out, bg):
    """Glass cards: put the footage, blurred and lifted a little, under each card (eng.mask from the last frame())."""
    if not (eng and eng.mask is not None): return out
    box = eng.mask.getbbox()
    if not box: return out
    x0, y0, x1, y1 = max(0, box[0] - 60), max(0, box[1] - 60), min(W, box[2] + 60), min(H, box[3] + 60)
    bl = bg.crop((x0, y0, x1, y1)).convert("RGB").filter(ImageFilter.GaussianBlur(26)).point(lambda v: int(v * 0.9 + 22))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); layer.paste(bl, (x0, y0), eng.mask.crop((x0, y0, x1, y1)))
    layer.alpha_composite(out); return layer


def bg_at(t):
    fp = os.path.join(work, "qa_bg.png")
    subprocess.run([FF, "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", os.path.join(work, "cut.mov"), "-frames:v", "1", fp], check=True)
    return Image.open(fp).convert("RGBA")


if mode == "cardqa":
    tiles = []
    for t in (float(x) for x in sys.argv[3].split(",")):
        im = bg_at(t); im.alpha_composite(glassed(frame(t), im)); tiles.append(im.convert("RGB").resize((360, 640)))
    sheet = Image.new("RGB", (360 * 4, 640 * max(1, (len(tiles) + 3) // 4)))
    for k, im in enumerate(tiles): sheet.paste(im, ((k % 4) * 360, (k // 4) * 640))
    sheet.save(os.path.join(work, "qa_cards.jpg")); print("qa_cards.jpg", len(tiles))
elif mode == "qa":
    tiles = []
    for c in chunks[::max(1, len(chunks) // 12)][:12]:
        t = min(c["end"], c["t1"]) - 0.04
        im = bg_at(t); im.alpha_composite(glassed(frame(t), im)); tiles.append(im.crop((0, 1000, 1080, 1600)).resize((540, 300)))
    sheet = Image.new("RGB", (540 * 3, 300 * max(1, (len(tiles) + 2) // 3)))
    for k, im in enumerate(tiles): sheet.paste(im, ((k % 3) * 540, (k // 3) * 300))
    sheet.save(os.path.join(work, "qa_captions.jpg")); print("qa_captions.jpg", len(tiles))
else:
    n = int(sys.argv[3])
    ff = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", FPS_STR, "-i", "-",
                           "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", os.path.join(work, "captions.mov")],
                          stdin=subprocess.PIPE)
    src = None
    if cards.GLASS:  # glass cards need the footage under them
        src = subprocess.Popen([FF, "-v", "error", "-i", os.path.join(work, "cut.mov"), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                               stdout=subprocess.PIPE)
    for f in range(n):
        fr = frame(f / FPS)
        if src:
            raw = src.stdout.read(W * H * 3)
            if len(raw) == W * H * 3: fr = glassed(fr, Image.frombytes("RGB", (W, H), raw))
        ff.stdin.write(fr.tobytes())
    ff.stdin.close()
    if ff.wait():
        raise subprocess.CalledProcessError(ff.returncode, ff.args)
    if src: src.stdout.close(); src.wait(); print(f"captions.mov {n} frames")
