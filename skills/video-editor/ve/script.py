"""Scripts for talking-to-camera explainers: hooks, lines and the explain cue on each line."""
import json
from pathlib import Path

from . import explain
from .motion_scenes import content_words
from .phrases import normalise
from .plan import PlanError

DEFAULT_WPM = 150
CAPTION_TYPES = {"keyword", "stat", "counter"}  # subtitles hide under these, so they may repeat the words


def wpm_for(language: dict) -> int:
    return int(language.get("wpm") or DEFAULT_WPM)


def _contains(line: str, quote: str) -> bool:
    return f" {normalise(quote)} " in f" {normalise(line)} "


def _quotes(cue: dict) -> list[str]:
    quotes = [cue["at"]] if isinstance(cue.get("at"), str) else []
    if isinstance(cue.get("until"), str):
        quotes.append(cue["until"])
    for entry in (cue.get("items") or cue.get("steps") or []):
        if isinstance(entry, dict) and isinstance(entry.get("at"), str):
            quotes.append(entry["at"])
    return quotes


def validate(script: dict) -> list[str]:
    if not isinstance(script, dict):
        return ["The script must be a JSON object."]
    errors = []
    if script.get("version") != 1:
        errors.append("version must be 1.")
    if script.get("format") != "explainer":
        errors.append('format must be "explainer".')
    hooks = script.get("hooks")
    if not isinstance(hooks, dict) or not hooks or not all(isinstance(text, str) and text.strip() for text in hooks.values()):
        errors.append("hooks must be an object of hook names to text.")
    elif script.get("hook") not in hooks:
        errors.append(f"hook must be one of {', '.join(hooks)}.")
    lines = script.get("lines")
    if not isinstance(lines, list) or not lines:
        return errors + ["lines must be a non-empty list."]
    for number, line in enumerate(lines, 1):
        if not isinstance(line, dict) or not isinstance(line.get("say"), str) or not line["say"].strip():
            errors.append(f"line {number} needs a say text.")
            continue
        cue = line.get("explain")
        if cue is None:
            continue
        problems = explain.validate_cue(cue, f"line {number}")
        if problems:
            errors.extend(problems)
            continue
        for quote in _quotes(cue):
            if not _contains(line["say"], quote):
                errors.append(f'line {number}: explain at quote "{quote}" is not in this line.')
        if cue["type"] not in CAPTION_TYPES:
            repeated = content_words(explain.shown_text(cue)) & content_words(line["say"])
            if repeated:
                errors.append(f"line {number}: the {cue['type']} cue repeats words spoken with it: "
                              f"{', '.join(sorted(repeated))}. Show different words, or use a keyword cue.")
    return errors


def load_script(path: Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PlanError(f"{path}: {exc.msg} on line {exc.lineno}, column {exc.colno}.") from exc
    except OSError as exc:
        raise PlanError(f"Could not read {path}: {exc}") from exc
    errors = validate(data)
    if errors:
        raise PlanError("\n".join(errors))
    return data


def spoken_lines(script: dict) -> list[str]:
    """What the person reads, in order: the chosen hook, then every line. Markup removed."""
    texts = [script["hooks"][script["hook"]]] + [line["say"] for line in script["lines"]]
    return [text.replace("*", "").strip() for text in texts]


def estimate(script: dict, wpm: int = DEFAULT_WPM) -> dict:
    seconds = [round(len(text.split()) / wpm * 60, 1) for text in spoken_lines(script)]
    return {"lines": seconds, "total": round(sum(seconds), 1)}
