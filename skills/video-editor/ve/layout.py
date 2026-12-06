"""Build the render layout from platform zones and profile settings."""
from dataclasses import asdict
import json
from pathlib import Path

from .presets import Zones


def build_layout(zones: Zones, accent: str, caption_font: str, style: str, fonts_dir: Path) -> dict:
    font = fonts_dir / f"{caption_font}.ttf"
    return {
        "width": 1080, "height": 1920, **asdict(zones), "accent": accent,
        "caption_font": str(font.resolve()) if font.is_file() else None, "style": style,
    }


def write_layout(work: str, layout: dict) -> str:
    path = Path(work) / "layout.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(layout, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return str(path)
