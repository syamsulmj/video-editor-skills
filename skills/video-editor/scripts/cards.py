"""Motion-graphic cards for room tours: white Apple-like cards, bold sans + serif italic, word-synced pops.

Scenes come from <work>/scenes.json (see SKILL.md and examples/scenes.json). All times are cut-timeline seconds.
Import: load(path) -> Engine with .frame(t, out) and .hide (caption hide ranges).
"""
import json, sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from editor_platform import FONTS, SHORTS
from layout import load as load_layout, rgb

W, H = 1080, 1920
INTER = str(SHORTS / "assets" / "fonts" / "Inter.ttf")
SERIF = FONTS / "InstrumentSerif-Italic.ttf"
INK, GREY, ORANGE, GREEN, BLUE = (29, 29, 31), (138, 138, 142), (240, 128, 74), (52, 199, 89), (64, 156, 255)
COLORS = {"orange": ORANGE, "blue": BLUE, "green": GREEN, "grey": GREY, "ink": INK}
CARD = (250, 249, 247)
GLASS = False  # scenes.json "cards": "glass" -> frosted see-through cards; overlay.py blurs the footage under them
_fc = {}


def inter(size, weight="Bold"):
    k = ("i", size, weight)
    if k not in _fc:
        f = ImageFont.truetype(INTER, size); f.set_variation_by_name(weight); _fc[k] = f
    return _fc[k]


def serif(size):
    k = ("s", size)
    if k not in _fc: _fc[k] = ImageFont.truetype(SERIF, size)
    return _fc[k]


def ease(x):
    x = min(1, max(0, x)); return 1 - (1 - x) ** 3


def back(x):
    x = min(1, max(0, x)); c = 1.7; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


# ---------- sprites ----------
def text(s, font, color=INK, track=0):
    l, t, r, b = font.getbbox(s)
    w = int(r - l + max(0, track) * len(s)) + 12; h = int(b - t) + 12
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if track:
        x = 6 - l
        for ch in s:
            d.text((x, 6 - t), ch, font=font, fill=color); x += font.getlength(ch) + track
    else:
        d.text((6 - l, 6 - t), s, font=font, fill=color)
    im.info["base"] = 6 - t  # sprite top -> baseline
    return im


def emoji(ch, size):
    if len(ch) == 1 and ch.isascii():
        return text(ch, inter(size))
    return render_emoji(ch, size, FONTS / "NotoColorEmoji.ttf", 109)


def render_emoji(ch, size, path, strike):
    font = ImageFont.truetype(path, strike)
    left, top, right, bottom = font.getbbox(ch)
    im = Image.new("RGBA", (max(1, right - left), max(1, bottom - top)))
    ImageDraw.Draw(im).text((-left, -top), ch, font=font, embedded_color=True)
    return im.crop(im.getbbox()).resize((size, size), Image.Resampling.LANCZOS)


def row(*parts, gap=14):
    w = sum(p.width for p in parts) + gap * (len(parts) - 1); h = max(p.height for p in parts)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); x = 0
    for p in parts: im.alpha_composite(p, (x, (h - p.height) // 2)); x += p.width + gap
    return im


def shadowed(im, blur=26, op=0.16, dy=10):
    pad = blur * 2
    out = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    a = Image.new("L", out.size, 0); a.paste(im.getchannel("A"), (pad, pad + dy))
    sa = a.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * op))
    if "shape" in im.info:  # glass: no shadow seen through the card itself
        m = Image.new("L", out.size, 0); m.paste(im.info["shape"], (pad, pad)); out.info["shape"] = m
        a = Image.new("L", out.size, 0); a.paste(im.info["shape"], (pad, pad + dy))
        sa = a.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * op))
        sa = ImageChops.multiply(sa, ImageChops.invert(m))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0)); sh.putalpha(sa)
    out.alpha_composite(sh); out.alpha_composite(im, (pad, pad)); out.info["pad"] = pad
    if "shape" in im.info: out.info["shape"] = m
    return out


def glow(im, pad=28):
    """Card-free text: a tight dark outline-shadow plus a wide soft one, so white text reads on any footage."""
    out = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    a = Image.new("L", out.size, 0); a.paste(im.getchannel("A"), (pad, pad + 3))
    tight = a.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(3)).point(lambda v: int(v * 0.9))
    wide = a.filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.55))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0)); sh.putalpha(ImageChops.lighter(tight, wide))
    out.alpha_composite(sh); out.alpha_composite(im, (pad, pad))
    out.info["pad"] = pad; out.info["base"] = im.info.get("base", 0) + pad
    return out


def card(w, h, r=36, fill=CARD, op=252, outline=(255, 255, 255)):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if GLASS and fill == CARD:
        # frosted glass: milky white that fades a little towards the bottom, bright rim; info["shape"] marks
        # where overlay.py blurs the footage behind it
        shape = Image.new("L", (w, h), 0); ImageDraw.Draw(shape).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
        grad = Image.linear_gradient("L").resize((w, h)).point(lambda v: int(170 - 50 * v / 255))
        im.paste(Image.new("RGBA", (w, h), (255, 255, 255, 255)), (0, 0), ImageChops.multiply(shape, grad))
        ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), r, outline=(255, 255, 255, 190), width=2)
        im.info["shape"] = shape
        return im
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=fill + (op,), outline=outline + (255,), width=2)
    return im


def tick(size=40, color=GREEN):
    s = size * 4; im = Image.new("RGBA", (s, s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((0, 0, s - 1, s - 1), fill=color)
    d.line([(s * .27, s * .52), (s * .44, s * .68), (s * .74, s * .35)], fill="white", width=int(s * .11), joint="curve")
    return im.resize((size, size), Image.LANCZOS)


def pill(label, icon=None, dark=False, size=34, h=78):
    content = text(label, inter(size, "SemiBold"), (255, 255, 255) if dark else INK)
    if icon == "tick": content = row(tick(int(size * 1.15)), content, gap=12)
    elif icon: content = row(emoji(icon, int(size * 1.25)), content, gap=12)
    im = card(content.width + 56, h, r=h // 2, fill=(28, 28, 30) if dark else CARD)
    im.alpha_composite(content, (28, (h - content.height) // 2))
    return shadowed(im, 20, 0.18, 8)


def label(s, dot=True, size=26, track=5, color=GREY):
    if GLASS and color == GREY: color = (62, 62, 66)  # light grey vanishes on frosted glass
    t = text(s.upper(), inter(size, "SemiBold"), color, track=track)
    if not dot: return t
    d = Image.new("RGBA", (16, 16), (0, 0, 0, 0)); ImageDraw.Draw(d).ellipse((0, 0, 15, 15), fill=ORANGE)
    return row(d, t, gap=12)


def tile(icon, name, w=140, h=146):
    im = card(w, h, r=26)
    im.alpha_composite(emoji(icon, 62), ((w - 62) // 2, 22))
    t = text(name, inter(22, "SemiBold"), INK); im.alpha_composite(t, ((w - t.width) // 2, 102))
    return shadowed(im, 18, 0.14, 6)


def part_sprite(p, dark=False):
    """A headline word: style sans (Inter Black) | serif (Instrument Serif Italic), optional colour and icon.
    dark=True (hook card): "ink" words turn white and grey words light grey."""
    st = p.get("style", "sans"); col = COLORS.get(p.get("color", "grey" if st == "serif-grey" else "ink"))
    if dark: col = {INK: (255, 255, 255), GREY: (178, 178, 184)}.get(col, col)
    if st == "sans": im = text(p["text"], inter(p.get("size", 80), "Black"), col)
    else: im = text(p["text"], serif(p.get("size", 90 if st == "serif" else 70)), col)
    if p.get("icon"):
        e = emoji(p["icon"], int(im.height * 0.8)); base = im.info["base"]
        out = Image.new("RGBA", (im.width + 14 + e.width, max(im.height, e.height)), (0, 0, 0, 0))
        out.alpha_composite(im, (0, 0)); out.alpha_composite(e, (im.width + 14, max(0, base - int(e.height * 0.9))))
        out.info["base"] = base; im = out
    return im


# ---------- engine ----------
class Engine:
    def __init__(self, scenes):
        self.el, self.dyn, self.hide = [], [], []
        for s in scenes: getattr(self, "s_" + s["type"])(s)

    def put(self, img, t0, t1, y, cx=540, kind="card", x=None):
        self.el.append({"img": img, "cx": cx if x is None else x + img.width / 2, "y": y, "t0": t0, "t1": t1, "kind": kind})

    def strike(self, x0, x1, y, t0, t1, dur=0.22):
        def draw(out, t):
            if not (t0 <= t < t1): return
            a = ease((t1 - t) / 0.2); p = ease((t - t0) / dur)
            ImageDraw.Draw(out).line([(x0, y), (x0 + (x1 - x0) * p, y)], fill=ORANGE + (int(240 * a),), width=8)
        self.dyn.append(draw)

    def bar(self, x, y, w, t0, t1, tfill, color):
        def draw(out, t):
            if not (t0 <= t < t1): return
            a = min(ease((t - t0) / 0.3), ease((t1 - t) / 0.22)); d = ImageDraw.Draw(out)
            d.rounded_rectangle((x, y, x + w, y + 14), 7, fill=(225, 223, 220, int(255 * a)))
            p = ease((t - tfill) / 0.6)
            if p > 0.01: d.rounded_rectangle((x, y, x + w * p, y + 14), 7, fill=color + (int(255 * a),))
        self.dyn.append(draw)

    # white card holding label + stacked headline lines (each word on its own beat) + optional pill
    # big statement ("muat je.", "luas."): card-free text by default, "style": "card" puts it on a white card
    def s_headline(self, s):
        bare = s.get("style", "bare") == "bare"
        if bare:  # no card behind it: words ~10% bigger than on a card
            s = {**s, "lines": [[{"size": 88 if p.get("style", "sans") == "sans" else 98, **p} for p in line] for line in s["lines"]]}
        self._headline(s, bare=bare)

    def _headline(self, s, dark=False, bare=False):
        # bare: no card, white text with glow() (dark=True colours); the sprite's glow pad is taken off x/y
        y0, t1 = s.get("y", 250), s["t1"]; y = y0; items = []; widths = []
        if s.get("label"):
            lab = label(s["label"], size=24 if bare else 20, track=4, color=(255, 255, 255) if bare else (178, 178, 184) if dark else GREY)
            if bare: lab = glow(lab, 18)
            items.append((lab, s.get("label_t", s["t0"]) + 0.08, None, y, "word")); widths.append(lab.width); y += 44
        for line in s["lines"]:
            sp = [((glow(im) if bare else im), t) for im, t in ((part_sprite(p, dark or bare), p.get("t", s["t0"])) for p in line)]
            base = max(im.info["base"] for im, _ in sp)
            below = max(im.height - im.info["base"] for im, _ in sp)
            P = sp[0][0].info.get("pad", 0) if bare else 0
            total = sum(im.width - 2 * P for im, _ in sp) + 16 * (len(sp) - 1); x = 540 - total / 2; widths.append(total)
            for im, t0 in sp:
                items.append((im, t0, x - P, y + base - im.info["base"] + P, "word")); x += im.width - 2 * P + 16
            y += base + below + 2 - 2 * P
        if s.get("pill"):
            p = s["pill"]; pl = pill(p["text"], p.get("icon"), size=26, h=58); pad = pl.info["pad"]
            items.append((pl, p["t"], None, y + 12, "pop")); widths.append(pl.width - 2 * pad); y += 12 + pl.height - 2 * pad
        cw = max(360, int(max(widths)) + 72); ch = int(y - y0) + 56
        if not bare:
            c = card(cw, ch, r=30, fill=(24, 24, 27), op=242, outline=(58, 58, 64)) if dark else card(cw, ch, r=30)
            self.put(shadowed(c, 20, 0.22 if dark else 0.14, 8), s["t0"], t1, y0 - 28)
        for im, t0, x, yy, kind in items:
            self.put(im, max(t0, s["t0"] + 0.08), t1, yy, x=x, kind=kind) if x is not None else self.put(im, max(t0, s["t0"] + 0.08), t1, yy, kind=kind)
        if s.get("hide_captions") is not None and s["hide_captions"] is not False:  # 0.0 is a valid start time
            self.hide.append((s["hide_captions"], t1) if isinstance(s["hide_captions"], (int, float)) else tuple(s["hide_captions"]))

    # opening hook: a dark card with the scroll-stopping line, on screen from the first frame
    def s_hook(self, s):
        # starts 0.35 s before the video so frame 0 (the feed cover) already shows the card and its first words
        bare = s.get("style", "bare") == "bare"  # card-free is the default; "style": "dark" for the dark card
        if bare:  # no card to hold it, so the words carry it: ~25% bigger than a headline
            s = {**s, "lines": [[{"size": 100 if p.get("style", "sans") == "sans" else 108, **p} for p in line] for line in s["lines"]]}
        self._headline({"t0": -0.35, **s}, dark=not bare, bare=bare)

    # "katil queen?" struck through -> "katil king. 👑"
    def s_strike(self, s):
        # card-free: light words with glow(), the old claim struck through, the new one white below
        y, t1 = s.get("y", 270), s["t1"]; a, b = s["from"], s["to"]
        q0 = text(a["text"], serif(a.get("size", 100)), (225, 225, 230)); q = glow(q0); P = q.info["pad"]
        self.put(q, a["t"], t1, y, kind="word")
        self.strike(540 - q0.width / 2 + 10, 540 + q0.width / 2 - 10, y + q0.height * 0.58, a["strike_t"], t1)
        self.put(glow(part_sprite({"style": "sans", "size": 96, **b}, dark=True)), b["t"], t1, y + q0.height + 10, kind="word")
        if s.get("hide_captions", True): self.hide.append((a["t"] - 0.05, t1))

    def s_pill(self, s):
        self.put(pill(s["text"], s.get("icon"), dark=s.get("dark", False), size=30, h=68), s["t0"], s["t1"], s.get("y", 300), kind="pop")

    # titled card whose icon tiles pop on their words, then all get ticks
    def s_tiles(self, s):
        n = len(s["items"]); step = 156; w = max(400, n * step + 60); y = s.get("y", 240)
        c = card(w, 236, r=30); c.alpha_composite(label(s["title"], size=20, track=4), (30, 24))
        self.put(shadowed(c), s["t0"], s["t1"], y)
        for k, it in enumerate(s["items"]):
            cx = 540 + (k - (n - 1) / 2) * (step if n > 2 else 166)
            self.put(tile(it["icon"], it["name"]), it["t"], s["t1"], y + 62, cx=cx, kind="pop")
            if s.get("tick_t") is not None:
                self.put(tick(36), s["tick_t"] + k * 0.07, s["t1"], y + 66, cx=cx + 50, kind="pop")

    # titled card with rows whose bars fill on a word (e.g. air sejuk / air panas)
    def s_bars(self, s):
        y = s.get("y", 240); n = len(s["rows"]); c = card(820, 120 + 94 * n)
        c.alpha_composite(label(s["title"]), (36, 30))
        for k, r in enumerate(s["rows"]):
            c.alpha_composite(row(emoji(r["icon"], 40), text(r["name"], inter(32, "SemiBold"))), (36, 92 + 94 * k))
        self.put(shadowed(c), s["t0"], s["t1"], y)
        for k, r in enumerate(s["rows"]):
            self.bar(540 - 410 + 36, y + 150 + 94 * k, 748, s["t0"], s["t1"], r["fill_t"], COLORS[r.get("color", "orange")])
            if r.get("note"):
                self.put(text(r["note"], serif(54), (206, 86, 28) if GLASS else ORANGE), r.get("note_t", r["fill_t"]), s["t1"], y + 86 + 94 * k, cx=860, kind="word")

    # summary card: rows appear on their words, tick (ok) or grey dash
    def s_checklist(self, s):
        y = s.get("y", 230); n = len(s["rows"]); c = card(500, 84 + 54 * n, r=30)
        c.alpha_composite(label(s["title"], size=20, track=4), (30, 24)); self.put(shadowed(c, 20, 0.14, 8), s["t0"], s["t1"], y)
        for k, r in enumerate(s["rows"]):
            ok = r.get("ok", True); ry = y + 70 + k * 54
            self.put(row(emoji(r["icon"], 32), text(r["name"], inter(28, "SemiBold"), INK if ok else GREY), gap=12), r["t"], s["t1"], ry, x=320, kind="pop")
            self.put(tick(30) if ok else text("—", inter(28, "SemiBold"), GREY), r["t"] + 0.08, s["t1"], ry + 2, cx=750, kind="pop")

    # closing: one white card with serif question + place name + sub, dark button under it
    def s_cta(self, s):
        t1 = s["t1"]; y0 = s.get("y", 250)
        q = text(s["question"], serif(56)) if s.get("question") else None
        name = row(emoji(s.get("icon", "📍"), 40), text(s["name"], inter(40, "Black")), gap=10)
        sub = label(s["sub"], dot=False, size=20, track=4) if s.get("sub") else None
        qh = q.height + 8 if q else 0; cw = max(name.width, q.width if q else 0) + 80
        c = card(cw, qh + 150, r=30)
        if sub: c.alpha_composite(sub, ((cw - sub.width) // 2, qh + 104))
        self.put(shadowed(c, 20, 0.14, 8), s["t0"], t1, y0)
        if q: self.put(q, s["t0"] + 0.08, t1, y0 + 28, kind="word")
        self.put(name, s["name_t"], t1, y0 + qh + 40, kind="word")
        if s.get("button"): self.put(pill(s["button"], dark=True, size=28, h=64), s["button_t"], t1, y0 + qh + 172, kind="pop")
        self.hide.append((s.get("hide_from", s["name_t"] - 0.1), t1))

    def frame(self, t, out=None):
        out = out or Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.mask = Image.new("L", (W, H), 0) if GLASS else None  # where the footage is blurred (glass cards)
        for e in self.el:
            if not (e["t0"] - 0.001 <= t < e["t1"]): continue
            im = e["img"]; tin = (t - e["t0"]) / (0.34 if e["kind"] == "card" else 0.3); tout = (e["t1"] - t) / 0.22
            a = min(ease(tin), ease(tout))
            s = 0.6 + 0.4 * back(tin) if e["kind"] == "pop" else (0.86 + 0.14 * back(tin)) * (0.96 + 0.04 * ease(tout)) if e["kind"] == "card" else 1.0
            blur = 10 * (1 - ease(tin)) + 10 * (1 - ease(tout))
            dy = (40 if e["kind"] == "card" else 18) * (1 - ease(tin)) if e["kind"] != "pop" else 0
            if abs(s - 1) > 0.001: im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BILINEAR)
            if blur > 0.5: im = im.filter(ImageFilter.GaussianBlur(blur))
            if a < 0.999: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
            pad = e["img"].info.get("pad", 0) * s
            x = int(e["cx"] - im.width / 2)
            y = int(e["y"] - pad + dy + ((e["img"].height - im.height) / 2 if e["kind"] in ("pop", "card") else 0))
            out.alpha_composite(im, (max(0, x), max(0, y)))
            if self.mask is not None and "shape" in e["img"].info:
                m = e["img"].info["shape"]
                if m.size != im.size: m = m.resize(im.size, Image.BILINEAR)
                if a < 0.999: m = m.point(lambda v: int(v * a))
                full = Image.new("L", (W, H), 0); full.paste(m, (max(0, x), max(0, y)))
                self.mask = ImageChops.lighter(self.mask, full)
        for d in self.dyn: d(out, t)
        return out


def load(path):
    global GLASS, ORANGE
    work = Path(path).parent
    layout = load_layout(work)
    configured = (work / "layout.json").is_file()
    ORANGE = rgb(layout["accent"]) if configured else (240, 128, 74)
    COLORS["orange"] = ORANGE
    d = json.load(open(path, encoding="utf-8")); GLASS = d.get("cards") == "glass"
    if configured:
        top, bottom = layout["card_top"], layout["card_bottom"]
        defaults = {"tiles": 240, "bars": 240, "checklist": 230, "strike": 270, "pill": 300}
        for scene in d["scenes"]:
            legacy = defaults.get(scene["type"], 250)
            scene["y"] = min(bottom, max(top, scene.get("y", legacy) + top - 220))
    return Engine(d["scenes"])
