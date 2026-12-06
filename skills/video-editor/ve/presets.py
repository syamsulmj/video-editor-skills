"""Platform export settings and placement bounds."""
from dataclasses import dataclass
import json

from .paths import skill_dir


@dataclass(frozen=True)
class Zones:
    caption_y: int
    caption_low: int
    card_top: int
    card_bottom: int
    margin_left: int
    margin_right: int


def load_platform(name: str) -> dict:
    path = skill_dir() / "presets" / "platforms.json"
    presets = json.loads(path.read_text(encoding="utf-8"))
    if name not in presets:
        raise KeyError(f"Unknown platform {name!r}. Choose from {', '.join(presets)}.")
    return presets[name]


def zones_for(platform: dict, caption_style: str = "subtitle") -> Zones:
    width, height = platform["width"], platform["height"]
    safe = platform["safe"]
    caption_low = int(height * (1 - safe["bottom"]))
    return Zones(
        caption_y=min(1200 if caption_style == "subtitle" else 1300, caption_low - 48),
        caption_low=caption_low,
        card_top=max(220, int(height * safe["top"])),
        card_bottom=int(height / 4),
        margin_left=int(width * safe["left"]),
        margin_right=int(width * safe["right"]),
    )
