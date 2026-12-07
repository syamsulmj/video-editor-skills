"""The animated explain layer: explain cues timed on the cut, placed clear of the face, drawn as HTML.

Times are cut-timeline seconds (words_cut.json). Positions are in the 1080x1920 output frame.
The page is drawn frame by frame by motion/render.mjs (alpha mode) and composited by overlay.py.
"""
import copy
import html
import math
import os
from pathlib import Path
import re

from .motion_scenes import STAGGER, content_words
from .plan import PlanError, _match
from . import explain

HOLD = {"keyword": 1.5, "stat": 2.5, "counter": 2.5}
DEFAULT_HOLD = 2.5
AFTER_LAST_ITEM = 1.5
DEFAULT_LAYOUT = {"keyword": "overlay", "counter": "overlay", "stat": "overlay"}  # every other type: split
CAPTION_TYPES = ("keyword", "stat", "counter")  # these are the caption while they show
GAP = 0.05            # seconds between one cue's end and the next one's start
BAND = 150            # half the height of an overlay cue
ABOVE_CAPTIONS = 330  # an overlay cue that keeps subtitles sits this far above them
CHIN_MARGIN = 200
LOWEST = 1410         # lowest overlay centre: TikTok's own text starts near y 1560
TOP = 330
SPLIT_CAPTION_Y = 880  # subtitles at the bottom of the speaker's half
CUTAWAY_CAPTION_Y = 1480  # cutaway content ends near y 1360; TikTok's own text starts near 1560
SPLIT_CHIN_MAX = 814   # the chin must sit above the subtitle line (880 minus half a line and a margin)
SPLIT_TRIM = 0.15      # a close face may lose this much of its top (forehead, hair) to fit
NO_FACE_CROP = 300
EASE = 0.3


def _entries_key(cue):
    return "items" if "items" in cue else "steps" if "steps" in cue else None


def time_cues(cues: list[dict], words: list) -> list[dict]:
    """Each cue with t0, t1, layout, and a time `t` on each item. Raises PlanError for a text-layer conflict."""
    timed, cursor = [], 0.0
    for cue in cues:
        cue = copy.deepcopy(cue)
        t0 = _match(words, cue["at"], cursor).start
        cue["t0"], cue["layout"] = t0, cue.get("layout", DEFAULT_LAYOUT.get(cue["type"], "split"))
        key = _entries_key(cue)
        last = t0
        if key:
            for i, entry in enumerate(cue[key]):
                entry["t"] = _match(words, entry["at"], t0).start if "at" in entry else round(t0 + i * STAGGER, 2)
                last = max(last, entry["t"])
        if "until" in cue:
            cue["t1"] = _match(words, cue["until"], t0).end
        elif cue["type"] in ("list", "flow"):
            cue["t1"] = round(last + AFTER_LAST_ITEM, 2)
        else:
            cue["t1"] = round(t0 + HOLD.get(cue["type"], DEFAULT_HOLD), 2)
        timed.append(cue)
        cursor = t0
    for earlier, later in zip(timed, timed[1:]):
        if earlier["t1"] > later["t0"] - GAP:
            earlier["t1"] = round(later["t0"] - GAP, 2)
    for number, cue in enumerate(timed, 1):
        if cue["t1"] <= cue["t0"]:
            raise PlanError(f"explain {number} ({cue['type']}) starts too close to the next cue to be seen.")
        if cue["type"] in CAPTION_TYPES:
            continue
        spoken = " ".join(w[2] for w in words if w[0] < cue["t1"] and w[1] > cue["t0"])
        repeated = content_words(explain.shown_text(cue)) & content_words(spoken)
        if repeated:
            raise PlanError(f"explain {number} ({cue['type']}) repeats the words said at that moment: "
                            f"{', '.join(sorted(repeated))}. Show different words, or use a keyword cue.")
    return timed


def place(timed: list[dict], faces: list, caption_y: int) -> list[dict]:
    """Overlay cues get `y` (centre), split cues get `crop_y` (top of the speaker crop)."""
    placed = []
    for cue, face in zip(timed, faces):
        cue = dict(cue)
        if cue["layout"] == "overlay":
            y = caption_y if cue["type"] in CAPTION_TYPES else caption_y - ABOVE_CAPTIONS
            if face:
                top, chin = face
                if not (y + BAND < top - 10 or y - BAND > chin):
                    y = chin + CHIN_MARGIN
                    if y > LOWEST:
                        y = max(TOP, top - CHIN_MARGIN)
            cue["y"] = int(y)
        elif cue["layout"] == "split":
            if not face:
                cue["crop_y"] = NO_FACE_CROP
            else:
                top, chin = face
                centred = (top + chin) / 2 - 480
                fit = min(chin - SPLIT_CHIN_MAX, top + SPLIT_TRIM * (chin - top))  # raise the chin, trim at most 15%
                cue["crop_y"] = int(min(960, max(0, centred, fit)))
                if chin - cue["crop_y"] > SPLIT_CHIN_MAX:
                    cue["hide_captions"] = True  # the face fills the half: subtitles would cover the mouth
        placed.append(cue)
    return placed


def caption_edits(timed: list[dict], chunks: dict, words: list) -> dict:
    """chunks.json with subtitles hidden under caption-type cues and lifted into the speaker's half in split."""
    edited = {**chunks, "hide": list(chunks.get("hide", [])), "ys": dict(chunks.get("ys", {}))}
    for cue in timed:
        if cue["type"] in CAPTION_TYPES or cue.get("hide_captions"):
            edited["hide"].append([cue["t0"], cue["t1"]])
    for k, ids in enumerate(chunks["chunks"]):
        a, b = words[ids[0]][0], words[ids[-1]][1]
        if any(c["layout"] == "split" and not c.get("hide_captions") and a < c["t1"] and b > c["t0"] for c in timed):
            edited["ys"][str(k)] = SPLIT_CAPTION_Y
        if any(c["layout"] == "cutaway" and a < c["t1"] and b > c["t0"] for c in timed):
            edited["ys"][str(k)] = CUTAWAY_CAPTION_Y  # no face to dodge: keep clear of the content above
    return edited


def frame_ranges(timed: list[dict], fps: float, total: int) -> list[tuple[int, int]]:
    """Frame numbers [a, z) where some cue is visible, merged and clamped to the cut length."""
    ranges = []
    for cue in sorted(timed, key=lambda c: c["t0"]):
        a, z = max(0, math.floor(cue["t0"] * fps)), min(total, math.ceil(cue["t1"] * fps) + 1)
        if a >= z:
            continue
        if ranges and a <= ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], max(ranges[-1][1], z))
        else:
            ranges.append((a, z))
    return ranges


def split_filters(timed: list[dict]) -> tuple[list[str], str]:
    """FFmpeg filters that move the speaker into the top half during split cues, easing in and out."""
    splits = [c for c in timed if c.get("layout") == "split"]
    if not splits:
        return [], "0:v"
    lines, last = [], "0:v"
    for k, cue in enumerate(splits):
        a, b, y = cue["t0"], cue["t1"], cue.get("crop_y", NO_FACE_CROP)
        shift = (f"min(1-pow(1-clip((t-{a})/{EASE},0,1),3),1-pow(1-clip(({b}-t)/{EASE},0,1),2))")
        lines += [f"[{last}]split=2[sb{k}][sc{k}]", f"[sc{k}]crop=1080:960:0:{y}[sk{k}]",
                  f"[sb{k}][sk{k}]overlay=x=0:y='{y}*(1-{shift})':enable='between(t,{a},{b})':eval=frame[sp{k + 1}]"]
        last = f"sp{k + 1}"
    return lines, last


# ---- the page -------------------------------------------------------------------------------------

LEAD = 0.15          # split and cutaway: the background lands before the content
OUT_FADE = 0.2


def _ink(accent: str) -> str:
    """White or near-black text on the accent colour, whichever reads better."""
    h = accent.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return "#ffffff"
    return "#14213d" if 0.299 * r + 0.587 * g + 0.114 * b > 170 else "#ffffff"


def _decimals(*values) -> int:
    return max((len(str(v).split(".")[1]) if "." in str(v) else 0) for v in values)


def lucide_dir() -> Path:
    """The Lucide icon set (lucide-static), installed next to the browser renderer by ve motion setup."""
    if os.environ.get("VE_LUCIDE_PATH"):
        return Path(os.environ["VE_LUCIDE_PATH"])
    from .motion import render_dir
    return render_dir() / "node_modules" / "lucide-static" / "icons"


def icon_svg(name: str) -> str | None:
    """Inline SVG for a Lucide icon name such as "camera" or "map-pin"; None for emoji or unknown names."""
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name or ""):
        return None
    path = lucide_dir() / f"{name}.svg"
    if not path.is_file():
        return None
    return re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S).strip()


def _glyph(icon: str, number: int, fallback: str = "") -> str:
    """HTML for an icon: a Lucide SVG, an emoji, or the fallback (a row number)."""
    if not icon:
        return html.escape(fallback)
    svg = icon_svg(icon)
    if svg:
        return svg
    if re.fullmatch(r"[a-z0-9-]+", icon):
        raise PlanError(f"explain {number}: no Lucide icon named '{icon}'. Pick one from lucide.dev/icons "
                        f"(run ve motion setup if the icons are missing), or use an emoji.")
    return html.escape(icon)


def _context(cue: dict, number: int, lead: float, out: float, base) -> dict:
    t0 = cue["t0"]
    rel = lambda t: round(max(lead, t - t0 + lead), 2)
    ctx = {**cue, "lead": lead, "out": out, "glyph": _glyph(cue.get("icon", ""), number)}
    entries = cue.get("items") or cue.get("steps") or []
    ctx["rows"] = [{**entry, "rt": rel(entry.get("t", t0)), "n": i, "arrow": i > 1,
                    "text": entry.get("text", ""), "label": entry.get("label", ""),
                    "glyph": _glyph(entry.get("icon", ""), number, str(i) if cue["type"] == "list" else "")}
                   for i, entry in enumerate(entries, 1)]
    if cue["type"] == "counter":
        ctx.update(dec=_decimals(cue["from"], cue["to"]), unit=cue.get("unit", ""))
    if cue["type"] == "compare":
        ctx.update(strike=round(lead + 0.5, 2), after_t=round(lead + 0.8, 2))
    if cue["type"] == "image":
        path = (base / cue["src"]).expanduser()
        if not path.is_file():
            raise PlanError(f"explain {number}: image not found: {path}")
        ctx["src"] = path.resolve().as_uri()
        if cue.get("frame") == "phone":
            dur = round(cue["t1"] - t0, 2)
            height = {"split": 420, "cutaway": 520}.get(cue["layout"], 380)
            ctx.update(phone=True, plain=False, ph=height, pw=round(height * 0.49),
                       pan=f"{round(lead + 0.4, 2)},{round(dur - 0.25 - lead - 0.4, 2)}" if cue.get("scroll") else "")
        else:
            ctx.update(phone=False, plain=True)
    return ctx


def _section(cue: dict, number: int, base) -> str:
    from .motion import render_template
    from .paths import skill_dir

    dur = round(cue["t1"] - cue["t0"], 2)
    layout = cue["layout"]
    lead = LEAD if layout in ("split", "cutaway") else 0.0
    out = round(dur - (EASE + 0.05 if layout == "split" else OUT_FADE), 2)
    template = (skill_dir() / "motion" / "explain" / f"{cue['type']}.html").read_text(encoding="utf-8")
    content = render_template(template, _context(cue, number, lead, out, base))
    if layout == "split":
        back = f'<div class="xsplit" data-in="panel" data-at="0" data-dur="{EASE}" data-out="{round(dur - EASE, 2)}"></div>'
        top = 720.0
    elif layout == "cutaway":
        back = f'<div class="xcut" data-in="cover" data-at="0" data-dur="0.25" data-out="{round(dur - OUT_FADE, 2)}"></div>'
        top = 380.0
    else:
        back, top = "", cue.get("y", 1200) / 2
    return (f'<section class="sc" data-tr="none" data-t0="{cue["t0"]}" data-t1="{cue["t1"]}">'
            f'{back}<div class="xc" style="top:{top}px">{content}</div></section>')


def build_page(placed: list[dict], accent: str, base) -> str:
    """One transparent 540x960 page (rendered at 2x) holding every cue at its own time."""
    import json
    from .paths import skill_dir

    root = skill_dir() / "motion"
    inter = skill_dir() / "assets/fonts/Inter.ttf"
    faces = (f"@font-face{{font-family:'Inter';src:url('{inter.as_uri()}');font-weight:100 900}}"
             if inter.is_file() else "")
    variables = f":root{{--accent:{accent};--accent-ink:{_ink(accent)};--display:Inter;--body:Inter}}"
    sections = "".join(_section(cue, number, base) for number, cue in enumerate(placed, 1))
    data = {"caps": [], "shakes": [], "flashes": [], "beats": [], "build": None, "brand": None}
    return ("<!DOCTYPE html><html><head><meta charset=\"utf-8\"><style>" + faces + variables +
            (root / "base.css").read_text(encoding="utf-8") + (root / "explain.css").read_text(encoding="utf-8") +
            "</style></head><body><div id=\"stage\">" + sections + "</div><div id=\"caps\"></div><div id=\"flash\"></div>"
            "<script>const TL=" + json.dumps(data) + ";</script><script>" +
            (root / "runtime.js").read_text(encoding="utf-8") + "</script></body></html>")


def render_frames(page, out, ranges: list[tuple[int, int]], fps, chunk: int, run=None) -> None:
    """Transparent PNG frames NNNNN.png for the given ranges, at most `chunk` frames per browser run."""
    if run is None:
        from . import motion
        run = lambda args: motion._run(motion.renderer(*args))
    batches, current, size = [], [], 0
    for a, z in ranges:
        while a < z:
            take = min(z - a, chunk - size)
            current.append(f"{a}-{a + take}")
            size += take
            a += take
            if size >= chunk:
                batches.append(current)
                current, size = [], 0
    if current:
        batches.append(current)
    for batch in batches:
        run(["alpha", page, out, ",".join(batch), fps])
