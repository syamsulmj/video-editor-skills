"""Camera-free promo: HTML scenes from a JSON plan, rendered frame by frame with headless Chromium."""
import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from . import glossary, machine
from . import motion_scenes as scenes_mod
from .paths import cache_dir, find_tool, skill_dir

FPS = 30
SCENE_TYPES = {
    "hook": {"dur": 4.0, "theme": "dark", "variants": ("flood", "question")},
    "problem": {"dur": 3.5, "theme": "dark", "variants": ()},
    "reveal": {"dur": 3.0, "theme": "light", "variants": ()},
    "feature": {"dur": 4.0, "theme": "light", "variants": ("phone", "cards", "pay", "confirm")},
    "relief": {"dur": 3.0, "theme": "light", "variants": ()},
    "endcard": {"dur": 4.0, "theme": "light", "variants": ()},
}
DEFAULT_VARIANT = {"hook": "question", "feature": "phone"}
STAGGER = scenes_mod.STAGGER
MAX_LINE_CHARS = 16     # a caption group must fit on one line at 50 px
REVEAL_DOCK = 1.25      # seconds after the reveal when the logo moves to the corner


# ---- plan and brand -------------------------------------------------------------------------------

def load_brand(path: Path) -> dict:
    brand = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("name", "colors"):
        if key not in brand:
            raise ValueError(f"brand file needs {key!r}.")
    colors = brand["colors"]
    for theme in ("dark", "light"):
        if not {"bg", "bg2", "fg", "muted", "card"} <= colors.get(theme, {}).keys():
            raise ValueError(f"brand colors.{theme} needs bg, bg2, fg, muted and card.")
    for key in ("accent", "accent_ink"):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", colors.get(key, "")):
            raise ValueError(f"brand colors.{key} must use #RRGGBB.")
    return brand


def load_plan(path: Path) -> dict:
    path = Path(path)
    plan = json.loads(path.read_text(encoding="utf-8"))
    if plan.get("format") != "motion-promo":
        raise ValueError('The plan needs "format": "motion-promo".')
    scenes = plan.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("The plan needs a list of scenes.")
    for i, scene in enumerate(scenes + list(plan.get("hooks", {}).values())):
        kind = scene.get("type")
        if kind not in SCENE_TYPES:
            raise ValueError(f"Scene {i + 1}: type must be one of {', '.join(SCENE_TYPES)}.")
        variant = scene.get("variant")
        if variant and variant not in SCENE_TYPES[kind]["variants"]:
            raise ValueError(f"Scene {i + 1}: {kind} variant must be one of {', '.join(SCENE_TYPES[kind]['variants'])}.")
        if "dur" in scene and not 0.5 <= float(scene["dur"]) <= 15:
            raise ValueError(f"Scene {i + 1}: dur must be between 0.5 and 15 seconds.")
        repeated = scenes_mod.text_layer_conflict(scene)
        if repeated:
            raise ValueError(f"Scene {i + 1}: the headline and the captions both show {', '.join(sorted(repeated))}. "
                             "One text layer per beat: use captions (say) or a headline (title), not both saying the same thing.")
    plan["_dir"] = str(path.parent)
    return plan


def apply_hook(plan: dict, name: str | None) -> dict:
    """Swap the opening scene for one of the alternative hooks."""
    if not name:
        return plan
    hooks = plan.get("hooks", {})
    if name not in hooks:
        raise ValueError(f"Unknown hook {name!r}. Choose from {', '.join(hooks) or 'none (the plan has no hooks)'}.")
    return {**plan, "scenes": [hooks[name]] + plan["scenes"][1:]}


# ---- tiny template engine ---------------------------------------------------------------------------

_EACH = re.compile(r"\{\{#each (\w+)\}\}(.*?)\{\{/each\}\}", re.S)
_IF = re.compile(r"\{\{#if (\w+)\}\}((?:(?!\{\{#if ).)*?)\{\{/if\}\}", re.S)


def _fill(text: str, ctx: dict) -> str:
    text = _IF_resolve(text, ctx)
    text = re.sub(r"\{\{\{([\w.@]+)\}\}\}", lambda m: str(ctx.get(m[1], "")), text)
    return re.sub(r"\{\{([\w.@]+)\}\}", lambda m: html.escape(str(ctx.get(m[1], "")), quote=True), text)


def _IF_resolve(text: str, ctx: dict) -> str:
    previous = None
    while previous != text:
        previous = text
        text = _IF.sub(lambda m: m[2] if ctx.get(m[1]) else "", text)
    return text


def render_template(text: str, ctx: dict) -> str:
    def expand(match):
        parts = []
        for item in ctx.get(match[1], []):
            local = {**ctx, **item} if isinstance(item, dict) else {**ctx, ".": item}
            parts.append(_fill(match[2], local))
        return "".join(parts)
    return _fill(_EACH.sub(expand, text), ctx)


# ---- scene data -----------------------------------------------------------------------------------

def _listed(items, y0, dy, t0=0.15, step=STAGGER):
    out = []
    for i, item in enumerate(items):
        item = dict(item) if isinstance(item, dict) else {".": item}
        item.update({"@i": i, "@t": round(t0 + i * step, 2), "@y": y0 + i * dy})
        out.append(item)
    return out


def photo_groups(scenes: list[dict], times: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Scenes in a row that show the same photo share one slow push, so the picture never restarts at a cut."""
    groups = []
    for i, scene in enumerate(scenes):
        photo = scene.get("photo")
        a = z = i
        while photo and a > 0 and scenes[a - 1].get("photo") == photo:
            a -= 1
        while photo and z + 1 < len(scenes) and scenes[z + 1].get("photo") == photo:
            z += 1
        groups.append((round(times[a][0], 3), round(times[z][1], 3)))
    return groups


def scene_context(scene: dict, brand: dict, base: Path, dur: float | None = None,
                  group: tuple[float, float] = (0, 0)) -> dict:
    kind = scene["type"]
    dur = float(dur if dur is not None else scene.get("dur", SCENE_TYPES[kind]["dur"]))
    ctx = {k: v for k, v in scene.items() if isinstance(v, (str, int, float))}
    ctx["tagline"] = scene.get("tagline", brand.get("tagline", ""))
    ctx["url"] = scene.get("url", brand.get("url", ""))
    ctx["cta"] = scene.get("cta", "")
    if scene.get("photo"):
        ctx["photo"] = scenes_mod.asset(base, scene["photo"])
    for key in ("title", "sub"):
        if key in scene:
            ctx[key] = _rich(scene[key])
    variant = scene.get("variant") or DEFAULT_VARIANT.get(kind)
    if kind == "hook":
        ctx.update(scenes_mod.hook_context(scene, dur, group))
    elif kind == "problem":
        ctx.update(scenes_mod.problem_context(scene, dur, group))
    elif kind == "feature" and variant == "phone":
        ctx.update(scenes_mod.phone_context(scene, brand, base, dur))
    elif kind == "feature" and variant == "cards":
        ctx.update(scenes_mod.cards_context(scene, base, dur))
    elif kind == "feature" and variant == "pay":
        ctx.update(scenes_mod.pay_context(scene, base, dur))
    elif kind == "feature" and variant == "confirm":
        ctx.update(scenes_mod.confirm_context(scene, base, dur))
    elif kind in ("relief",):
        ctx.update(kb0=group[0], kb1=group[1])
    lw, lh = logo_metrics(brand, base)
    # where the brand layer puts the logo, so the lines under it never collide with it
    reveal_bottom = 300 + lh / 2
    ctx["tag_y"] = int(reveal_bottom + 62 + 52) if kind == "reveal" else 0
    ctx["tag_out"] = round(1.2, 2)
    end_s = min(1.2, 250 / lh)
    end_bottom = 236 + lh * end_s / 2
    if kind == "endcard":
        ctx["tag_y"] = int(end_bottom + 58 + 38)
        ctx["pill_y"] = ctx["tag_y"] + 66
        ctx["cta_y"] = ctx["pill_y"] + 82
    return ctx


def logo_metrics(brand: dict, base: Path) -> tuple[float, float]:
    logo = brand.get("logo")
    width = float(brand.get("logo_width", 200))
    if not logo:
        return width, 120.0
    return scenes_mod.logo_size(Path(base) / logo, width)


def _rich(text: str) -> str:
    return scenes_mod._rich(text)


def logo_html(brand: dict, base: Path) -> str:
    logo = brand.get("logo")
    if not logo:
        return ""
    path = (base / logo)
    if not path.is_file():
        raise ValueError(f"The brand logo is missing: {path}")
    if path.suffix.lower() == ".svg":
        return re.sub(r"<\?xml.*?\?>", "", path.read_text(encoding="utf-8")).strip()
    return f'<img src="{path.resolve().as_uri()}" alt="">'


def wordmark_html(brand: dict) -> str:
    parts = brand.get("wordmark") or [brand["name"]]
    head = html.escape(parts[0])
    return head + "".join(f"<span>{html.escape(p)}</span>" for p in parts[1:])


# ---- timeline -------------------------------------------------------------------------------------

class _Events(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found, self.moments = [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if any(k in a for k in ("data-sfx", "data-shake", "data-flash")):
            self.found.append(a)
        if a.get("data-in") in ("pop", "rise", "drop", "slide-l", "slide-r", "left", "right", "flip", "zoom", "fade", "stack", "ring"):
            self.moments.append(float(a.get("data-at", 0)))


def scene_events(markup: str, t0: float) -> dict:
    parser = _Events()
    parser.feed(markup)
    sfx, shakes, flashes = [], [], []
    for a in parser.found:
        if float(a.get("data-at", 0)) < 0:
            continue          # already on screen when the scene starts: no sound of its own
        t = round(t0 + float(a.get("data-at", 0)), 3)
        if a.get("data-sfx"):
            sfx.append((t, a["data-sfx"], 1.0))
        if a.get("data-shake"):
            shakes.append([t, float(a["data-shake"])])
        if a.get("data-flash"):
            flashes.append([t, round(t + 0.1, 3), "#ffffff", 0.9])
    return {"sfx": sfx, "shakes": shakes, "flashes": flashes,
            "moments": sorted(round(t0 + x, 3) for x in parser.moments if x >= 0)}


def load_timing(work: Path) -> list | None:
    path = Path(work) / "timing.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8")).get("scenes")


def template_for(scene: dict) -> str:
    kind = scene["type"]
    variant = scene.get("variant") or DEFAULT_VARIANT.get(kind)
    name = f"{kind}-{variant}" if variant else kind
    path = skill_dir() / "motion" / "scenes" / f"{name}.html"
    return path.read_text(encoding="utf-8")


def parse_say(text: str) -> tuple[list[str], set[str]]:
    """Words of a spoken line. *word* marks the stressed word."""
    words, stressed = [], set()
    for token in text.split():
        core = token.rstrip(".,!?;:")
        mark = len(core) > 2 and core.startswith("*") and core.endswith("*")
        clean = token.replace("*", "")
        words.append(clean)
        if mark:
            stressed.add(glossary.norm(clean))
    return words, stressed


def caption_groups(words: list[dict], stressed: set[str], y: int = 690, per_group: int = 3) -> list[dict]:
    groups, current = [], []
    for i, w in enumerate(words):
        current.append({"w": w["w"], "t": round(w["start"], 2), "hl": int(glossary.norm(w["w"]) in stressed)})
        gap = words[i + 1]["start"] - w["end"] if i + 1 < len(words) else 9
        chars = sum(len(x["w"]) + 1 for x in current) + (len(words[i + 1]["w"]) if i + 1 < len(words) else 0)
        if len(current) >= per_group or re.search(r"[.?!,]$", w["w"]) or gap > 0.35 or chars > MAX_LINE_CHARS:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    out = []
    for i, g in enumerate(groups):
        t0 = g[0]["t"] - 0.05
        last_end = words[min(len(words) - 1, sum(len(x) for x in groups[:i + 1]) - 1)]["end"]
        t1 = groups[i + 1][0]["t"] - 0.05 if i + 1 < len(groups) else last_end + 0.3
        out.append({"t0": round(t0, 2), "t1": round(max(t1, t0 + 0.3), 2), "y": y, "words": g})
    return out


def spread_words(tokens: list[str], t0: float, t1: float) -> list[dict]:
    """Voice-free timing: share the window by word length."""
    weights = [max(2, len(t)) for t in tokens]
    total, t, out = sum(weights), t0, []
    for token, weight in zip(tokens, weights):
        span = (t1 - t0) * weight / total
        out.append({"w": token, "start": round(t, 2), "end": round(t + span * 0.85, 2)})
        t += span
    return out


MAX_QUIET = 2.2      # seconds without a new visual beat before `ve motion check` warns


def quiet_gaps(moments: list[float], t0: float, t1: float, limit: float = MAX_QUIET) -> list[tuple[float, float]]:
    """Stretches of a scene longer than `limit` seconds where nothing new appears."""
    marks = sorted({t0, t1, *[x for x in moments if t0 <= x <= t1]})
    return [(a, b) for a, b in zip(marks, marks[1:]) if b - a > limit]


def build_timeline(plan: dict, brand: dict, work: Path | None = None) -> dict:
    base = Path(plan["_dir"])
    timing = load_timing(work) if work else None
    gloss = brand.get("glossary", {})
    scenes_in = plan["scenes"]
    # pass 1: times and themes
    spans, t = [], 0.0
    for i, scene in enumerate(scenes_in):
        dur = float(scene.get("dur", SCENE_TYPES[scene["type"]]["dur"]))
        t0, t1 = (timing[i]["start"], timing[i]["end"]) if timing and i < len(timing) else (t, t + dur)
        spans.append((t0, t1))
        t = t1
    groups = photo_groups(scenes_in, spans)
    scenes, sfx, shakes, flashes, caps, beats, warnings = [], [], [], [], [], [], []
    for i, scene in enumerate(scenes_in):
        info = SCENE_TYPES[scene["type"]]
        t0, t1 = spans[i]
        theme = scene.get("theme", info["theme"])
        markup = render_template(template_for(scene), scene_context(scene, brand, base, t1 - t0, groups[i]))
        ev = scene_events(markup, t0)
        sfx += ev["sfx"]; shakes += ev["shakes"]; flashes += ev["flashes"]
        tr = scene.get("transition", "cut" if i == 0 else "punch")
        if tr == "whip":
            sfx.append((round(t0, 3), "whoosh", 0.7))
        if i and theme == "light" and scenes[-1]["theme"] == "dark":
            sfx.append((round(max(0, t0 - 1.5), 3), "riser", 1.0))
            flashes.append([round(t0, 3), round(t0 + 0.12, 3), "#ffffff", 0.95])
        scenes.append({"i": i, "type": scene["type"], "t0": round(t0, 3), "t1": round(t1, 3), "theme": theme,
                       "tr": tr, "html": markup, "photo": bool(scene.get("photo"))})
        spoken = []
        if scene.get("say"):
            tokens, stressed = parse_say(scene["say"])
            if timing and i < len(timing) and timing[i].get("words"):
                words = glossary.apply_words(timing[i]["words"], gloss)
            else:
                words = spread_words([glossary.apply_text(x, gloss) for x in tokens], t0 + 0.35, t1 - 0.3)
            light = theme == "light" and not scene.get("photo")
            made = caption_groups(words, stressed, scene.get("caption_y", 690 if scene["type"] == "endcard" else 670))
            caps += [{**g, "light": light} for g in made]
            spoken = [w["t"] for g in made for w in g["words"]]
            beats += [w["t"] for g in made for w in g["words"] if w["hl"]]
        for a, b in quiet_gaps(ev["moments"] + spoken, t0, t1):
            warnings.append(f"Scene {i + 1} ({scene['type']}): nothing new on screen from {a:.1f} s to {b:.1f} s. Add a beat or shorten it.")
    timeline = {"scenes": scenes, "dur": round(spans[-1][1] + 0.2, 2), "sfx": sorted(sfx), "shakes": sorted(shakes),
                "flashes": flashes, "caps": caps, "beats": sorted(set(round(b, 2) for b in beats)),
                "warnings": warnings, "build": None, "brand": None}
    add_brand_events(timeline, brand)
    timeline["sfx"].sort()
    return timeline


def add_brand_events(timeline: dict, brand: dict) -> None:
    """The logo layer: a slam at the reveal, a corner lockup, hidden over photos, a big return on the end card."""
    scenes = timeline["scenes"]
    reveal = next((s["t0"] for s in scenes if s["type"] == "reveal"), None)
    end = next((s["t0"] for s in scenes if s["type"] == "endcard"), None)
    if reveal is None and end is None:
        return
    start = reveal if reveal is not None else end
    hides = [[s["t0"], s["t1"]] for s in scenes if s["type"] == "relief" and s["photo"]]
    tips = [round(x + 0.45, 2) for x in (reveal, end) if x is not None]
    timeline["brand"] = {"reveal": start, "dock": round(start + REVEAL_DOCK, 2), "end": end, "hides": hides, "tips": tips}
    if reveal is not None:
        timeline["build"] = [round(max(0.0, reveal - 1.3), 3), reveal]
        timeline["sfx"].append((reveal, "boom", 1.0))
        timeline["shakes"].append([reveal, 14.0])
        timeline["flashes"].append([reveal, round(reveal + 0.1, 3), "#ffffff", 0.9])
    if end is not None:
        timeline["sfx"].append((end, "boom", 0.8))
        timeline["shakes"].append([end, 10.0])
    timeline["sfx"] += [(t, "ding", 0.35) for t in tips]
    timeline["shakes"].sort()


# ---- page -----------------------------------------------------------------------------------------

def css_vars(brand: dict, base: Path) -> str:
    c, fonts = brand["colors"], brand.get("fonts", {})
    faces = ""
    for name, file in (brand.get("font_files") or {}).items():
        faces += f"@font-face{{font-family:'{name}';src:url('{(base / file).resolve().as_uri()}')}}"
    inter = skill_dir() / "assets/fonts/Inter.ttf"
    if inter.is_file():
        faces += f"@font-face{{font-family:'Inter';src:url('{inter.as_uri()}');font-weight:100 900}}"
    values = {"display": fonts.get("display", "Inter"), "body": fonts.get("body", "Inter"),
              "mono": fonts.get("mono", "ui-monospace"), "accent": c["accent"], "accent-ink": c["accent_ink"],
              "warn": c.get("warn", "#e5484d"), "ok": c.get("ok", "#30a46c"), "cap-hl": c.get("caption", c["accent"]),
              "cap-hl-light": c.get("caption_light", c["accent"]), "logo-w": f"{float(brand.get('logo_width', 200)):g}px"}
    for theme, short in (("dark", "d"), ("light", "l")):
        for key, value in c[theme].items():
            values[f"{short}-{key}"] = value
    root = ":root{" + ";".join(f"--{k}:{v}" for k, v in values.items()) + "}"
    return faces + root


def build_page(plan: dict, brand: dict, work: Path | None = None) -> tuple[str, dict]:
    timeline = build_timeline(plan, brand, work)
    base = Path(plan["_dir"])
    sections = "".join(
        f'<section class="sc theme-{s["theme"]}" data-t0="{s["t0"]}" data-t1="{s["t1"]}" data-tr="{s["tr"]}">{s["html"]}</section>'
        for s in timeline["scenes"])
    data = {k: timeline[k] for k in ("dur", "caps", "shakes", "flashes", "beats", "build", "brand")}
    layer = ('<div id="glow"></div><div id="brand"><div id="bl">' + logo_html(brand, base) + '</div><div id="bw">' +
             wordmark_html(brand) + "</div></div>")
    root = skill_dir() / "motion"
    page = ("<!DOCTYPE html><html><head><meta charset=\"utf-8\"><style>" + css_vars(brand, base) +
            (root / "base.css").read_text(encoding="utf-8") + "</style></head><body><div id=\"stage\">" + sections + layer +
            "</div><div id=\"caps\"></div><div id=\"flash\"></div><script>const TL=" + json.dumps(data) +
            ";</script><script>" + (root / "runtime.js").read_text(encoding="utf-8") + "</script></body></html>")
    return page, timeline


# ---- rendering ------------------------------------------------------------------------------------

def render_dir() -> Path:
    return cache_dir() / "render"


def node_path() -> str | None:
    return shutil.which("node")


def playwright_ready() -> bool:
    return (render_dir() / "node_modules" / "playwright").is_dir() or bool(os.environ.get("VE_PLAYWRIGHT_PATH"))


def chunk_ranges(total: int, size: int) -> list[tuple[int, int]]:
    return [(a, min(a + size, total)) for a in range(0, total, max(1, size))]


def _run(command, **kw):
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip()[-1500:] or f"{command[0]} failed.")
    return result


def renderer(*args) -> list[str]:
    node = node_path()
    if not node:
        raise RuntimeError("Node.js is needed for the camera-free promo. Run ve motion setup, or install Node.js.")
    if not playwright_ready():
        raise RuntimeError("The browser renderer is not installed. Run ve motion setup.")
    return [node, str(skill_dir() / "motion" / "render.mjs"), *map(str, args)]


def write_page(plan, brand, work: Path) -> tuple[Path, dict]:
    page, timeline = build_page(plan, brand, work)
    folder = Path(work) / "motion"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "scene.html").write_text(page, encoding="utf-8")
    (folder / "timeline.json").write_text(json.dumps({k: v for k, v in timeline.items() if k != "scenes"} |
                                                     {"scenes": [{k: v for k, v in s.items() if k != "html"}
                                                                 for s in timeline["scenes"]]}, indent=1), encoding="utf-8")
    return folder / "scene.html", timeline


def render_stills(plan, brand, work: Path, times: list[float]) -> list[Path]:
    page, _ = write_page(plan, brand, work)
    out = page.parent / "stills"
    out.mkdir(exist_ok=True)
    _run(renderer("stills", page, out, ",".join(str(t) for t in times)))
    return sorted(out.glob("t*.png"))


def render_video(plan, brand, work: Path, video: Path, chunk: int | None = None, upto: float | None = None, log=print) -> Path:
    page, timeline = write_page(plan, brand, work)
    folder = page.parent
    total = int(round((upto if upto else timeline["dur"]) * FPS))
    size = chunk or machine.settings()["chunk_frames"]
    ffmpeg = find_tool("ffmpeg")
    segments = []
    for n, (a, z) in enumerate(chunk_ranges(total, size)):
        seg = folder / f"seg_{n:03d}_{a}_{z}.mp4"
        segments.append(seg)
        if seg.is_file():
            continue
        frames = folder / "frames"
        shutil.rmtree(frames, ignore_errors=True)
        frames.mkdir()
        log(f"Frames {a}-{z} of {total}")
        _run(renderer("frames", page, frames, a, z, FPS))
        part = seg.with_suffix(".part.mp4")
        _run([ffmpeg, "-y", "-v", "error", "-framerate", str(FPS), "-start_number", str(a), "-i",
              str(frames / "%05d.jpg"), "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-pix_fmt",
              "yuv420p", "-threads", "2", str(part)])
        part.replace(seg)
        shutil.rmtree(frames, ignore_errors=True)
    listing = folder / "segments.txt"
    listing.write_text("".join(f"file '{s.name}'\n" for s in segments), encoding="utf-8")
    silent = folder / "video.mp4"
    _run([ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(silent)])
    return silent


def render_setup(log=print) -> None:
    """Install Playwright and its Chromium into the cache (no root needed)."""
    node = node_path()
    npm = shutil.which("npm")
    if not node or not npm:
        raise RuntimeError("Node.js is needed for the camera-free promo. Install Node.js 18 or newer and run ve motion setup again.")
    folder = render_dir()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "package.json").write_text('{"name":"ve-render","private":true}\n', encoding="utf-8")
    log("Installing the browser renderer (about 300 MB)...")
    _run([npm, "install", "--no-audit", "--no-fund", "playwright@1", "lucide-static@0"], cwd=folder)  # + Lucide icons
    cli = folder / "node_modules" / "playwright" / "cli.js"
    _run([node, str(cli), "install", "chromium"], cwd=folder)


def chromium_installed() -> bool:
    base = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or {
        "darwin": Path.home() / "Library/Caches/ms-playwright",
        "win32": Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ms-playwright"}.get(
        __import__("sys").platform, Path.home() / ".cache/ms-playwright"))
    return base.is_dir() and any(base.glob("chromium*"))


def renderer_status() -> str:
    """Empty when the browser renderer is ready, otherwise what is missing."""
    if not node_path():
        return "Node.js is missing."
    if not playwright_ready():
        return "Playwright is not installed."
    if not chromium_installed():
        return "The Chromium browser is not installed."
    return ""
