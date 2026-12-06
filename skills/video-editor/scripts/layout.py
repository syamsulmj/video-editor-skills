"""Read render placement settings with defaults for legacy work folders."""
import json
from pathlib import Path

DEFAULT = {
    "width": 1080, "height": 1920, "caption_y": 1200, "caption_low": 1560,
    "card_top": 220, "card_bottom": 480, "margin_left": 65, "margin_right": 173,
    "accent": "#FF6A00", "caption_font": None, "style": "subtitle",
}


def load(work: str) -> dict:
    try:
        overrides = json.loads((Path(work) / "layout.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        overrides = {}
    return {**DEFAULT, **overrides}


def rgb(color: str) -> tuple[int, int, int]:
    value = color.removeprefix("#")
    return tuple(int(value[index:index + 2], 16) for index in (0, 2, 4))
