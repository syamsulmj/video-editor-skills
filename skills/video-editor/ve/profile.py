"""Persistent editing preferences."""
import json
import os
from pathlib import Path
import re
import tempfile

from .models import MODELS
from .paths import config_dir

DEFAULTS = {
    "language": "auto", "reply_language": "auto", "platform": "tiktok",
    "caption_style": "subtitle", "caption_font": "Inter", "accent": "#FF6A00",
    "hook": "ask", "cuts": "ask", "music": "none", "inbox": "~/Videos/Edit Me",
    "cards": "auto", "grade": True, "sfx": True, "whisper_model": "large-v3-turbo-q5_0",
    "machine": "auto", "ai_voice": "off", "tidy": True,
}
ENUMS = {
    "platform": ("tiktok", "reels", "shorts"),
    "caption_style": ("subtitle", "karaoke"),
    "hook": ("ask", "always", "never"),
    "cuts": ("ask", "cut", "keep"),
    "cards": ("auto", "minimal", "none", "glass"),
    "whisper_model": ("auto", *MODELS, "turbo-q5"),
    "machine": ("auto", "full", "lite"),
    "ai_voice": ("off", "on"),
}


def path() -> Path:
    return config_dir() / "profile.json"


def needs_setup() -> bool:
    return not path().is_file()


def set_value(profile: dict, key: str, value: str) -> dict:
    if key not in DEFAULTS:
        raise ValueError(f"Unknown profile setting {key!r}. Choose from {', '.join(DEFAULTS)}.")
    if isinstance(DEFAULTS[key], bool):
        if isinstance(value, str) and value.lower() in ("true", "false"):
            value = value.lower() == "true"
        if not isinstance(value, bool):
            raise ValueError(f"{key} must be true or false.")
    elif not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} needs a text value.")
    if key in ENUMS and value not in ENUMS[key]:
        raise ValueError(f"{key} must be one of {', '.join(ENUMS[key])}.")
    if key == "accent" and not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError("The accent must use #RRGGBB.")
    return {**profile, key: value}


def load() -> tuple[dict, list[str]]:
    try:
        stored = json.loads(path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return DEFAULTS.copy(), []
    except (ValueError, OSError) as exc:
        return DEFAULTS.copy(), [f"Could not read profile.json. I will use defaults. {exc}"]
    if not isinstance(stored, dict):
        return DEFAULTS.copy(), ["profile.json must contain settings. I will use defaults."]
    settings = DEFAULTS.copy()
    problems = []
    for key, value in stored.items():
        try:
            settings = set_value(settings, key, value)
        except ValueError as exc:
            problems.append(f"profile.json: {exc}")
    return settings, problems


def save(profile: dict) -> Path:
    target = path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as file:
        temp = Path(file.name)
        try:
            json.dump(profile, file, ensure_ascii=False, indent=2)
            file.write("\n")
            file.close()
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)
    return target
