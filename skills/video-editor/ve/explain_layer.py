"""The animated explain layer: explain cues timed on the cut, placed clear of the face, drawn as HTML.

Times are cut-timeline seconds (words_cut.json). Positions are in the 1080x1920 output frame.
The page is drawn frame by frame by motion/render.mjs (alpha mode) and composited by overlay.py.
"""
import copy
import math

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
            cue["crop_y"] = int(min(960, max(0, (face[0] + face[1]) / 2 - 480))) if face else NO_FACE_CROP
        placed.append(cue)
    return placed


def caption_edits(timed: list[dict], chunks: dict, words: list) -> dict:
    """chunks.json with subtitles hidden under caption-type cues and lifted into the speaker's half in split."""
    edited = {**chunks, "hide": list(chunks.get("hide", [])), "ys": dict(chunks.get("ys", {}))}
    for cue in timed:
        if cue["type"] in CAPTION_TYPES:
            edited["hide"].append([cue["t0"], cue["t1"]])
    for k, ids in enumerate(chunks["chunks"]):
        a, b = words[ids[0]][0], words[ids[-1]][1]
        if any(c["layout"] == "split" and a < c["t1"] and b > c["t0"] for c in timed):
            edited["ys"][str(k)] = SPLIT_CAPTION_Y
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
