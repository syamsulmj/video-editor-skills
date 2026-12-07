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


def _line_label(number: int, text: str) -> str:
    words = text.split()
    return f'line {number} "{" ".join(words[:8])}{" …" if len(words) > 8 else ""}"'


def match(script: dict, words: list) -> tuple[dict, list[str]]:
    """An edit plan that keeps the best take of every script line, in script order.

    Quotes are the words Whisper heard (not the script text), so they resolve against the transcript.
    When the opening words of the chosen take were also said earlier, `nth` picks the right one.
    """
    from . import phrases, voiceover

    as_dicts = [{"w": w, "start": s, "end": e} for s, e, w in words]
    cues_by_line = [None] + [line.get("explain") for line in script["lines"]]  # the hook has no cue
    cursor, keep, cues, warnings = 0.0, [], [], []
    for number, text in enumerate(spoken_lines(script), 1):
        takes = [take for take in voiceover.find_takes(text, as_dicts) if take["start"] >= cursor]
        take = voiceover.choose(takes)
        if take is None:
            warnings.append(f"Not found in the recording: {_line_label(number, text)}")
            continue
        said = [w for _, _, w in words[take["first"]:take["last"] + 1]]
        if len(said) <= 3:
            entry = {"say": " ".join(said)}
            opening = entry["say"]
        else:
            entry = {"from": " ".join(said[:3]), "to": " ".join(said[-3:])}
            opening = entry["from"]
        nth = 1
        while phrases.find(words, opening, cursor, nth).i0 != take["first"]:
            nth += 1
        if nth > 1:
            entry["nth"] = nth
        keep.append(entry)
        if cues_by_line[number - 1]:
            cues.append(cues_by_line[number - 1])
        cursor = take["end"]
    if not keep:
        raise PlanError("None of the script was found in the recording.")
    plan = {"version": 1, "format": "explainer", "platform": script.get("platform", "tiktok"),
            "language": script.get("language", "en"), "keep": keep, "captions": {"key": []}, "cards": []}
    if cues:
        plan["explain"] = cues
    return plan, warnings
