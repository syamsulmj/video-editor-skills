"""Language-specific transcription hints and optional glossary overrides."""
import json
from pathlib import Path
import re

from .paths import config_dir, skill_dir
from .phrases import Word, normalise


def load_language(code: str) -> dict:
    neutral = {"code": code, "fillers": [], "prompt": "", "glossary": {}, "recommended_model": None}
    if not re.fullmatch(r"[a-z]{2,3}", code):
        return neutral
    file = skill_dir() / "languages" / f"{code}.json"
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return neutral


def load_user_glossary() -> dict[str, str]:
    try:
        lines = (config_dir() / "glossary.txt").read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return {}
    glossary = {}
    for line in lines:
        if line.lstrip().startswith("#"):
            continue
        heard, separator, correction = line.partition("=>")
        if separator and heard.strip() and correction.strip():
            glossary[heard.strip()] = correction.strip()
    return glossary


def read_transcript(path: Path) -> list[Word]:
    transcript = json.loads(path.read_text(encoding="utf-8"))
    return [(word["start"], word["end"], word["w"])
            for chunk in transcript["chunks"] for word in chunk.get("words", [])]


def suggest_keep(words: list[Word], language: dict, max_gap: float = 0.30) -> list[tuple[float, float]]:
    fillers = {normalise(word) for word in language["fillers"] if len(normalise(word).split()) == 1}
    ranges = []
    active = None
    for start, end, word in words:
        filler = normalise(word) in fillers
        if active and (filler or start - active[1] > max_gap):
            ranges.append(active)
            active = None
        if not filler:
            active = (active[0] if active else start, end)
    if active:
        ranges.append(active)
    return ranges
