"""Scripts for talking-to-camera explainers: hooks, lines and the explain cue on each line."""
import json
import os
from pathlib import Path
import shutil
import tempfile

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


def _spoken(text: str) -> str:
    return text.replace("*", "").strip()


def spoken_lines(script: dict) -> list[str]:
    """What the person reads, in order: the chosen hook, then every line. Markup removed."""
    texts = [script["hooks"][script["hook"]]] + [line["say"] for line in script["lines"]]
    return [_spoken(text) for text in texts]


def _replace(path: Path, text: str) -> None:
    """Write through a temporary file, so a reader sees the old script or the new one and never half of one."""
    handle, part = tempfile.mkstemp(suffix=".part", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(text)
        shutil.copymode(path, part)
        os.replace(part, path)
    finally:
        Path(part).unlink(missing_ok=True)


def rewrite(path: Path, rows: list[str]) -> None:
    """Put edited lines into the script: the first row is the chosen hook, the rest are the lines.

    A row nobody changed keeps its line as it was, cue and markup included; a changed one is only its text.
    The previous version is kept next to the script as NAME.bak. An invalid result leaves both files alone.
    """
    path = Path(path).resolve()
    old = load_script(path)
    rows = [row.strip() for row in rows if _spoken(row)]
    if not rows:
        raise PlanError("Write at least the opening hook and one line.")
    hook = old["hooks"][old["hook"]]
    unused = list(old["lines"])
    lines = []
    for row in rows[1:]:
        same = next((i for i, line in enumerate(unused) if _spoken(line["say"]) == _spoken(row)), None)
        lines.append({"say": row} if same is None else unused.pop(same))
    hooks = {**old["hooks"], old["hook"]: hook if _spoken(hook) == _spoken(rows[0]) else rows[0]}
    new = {**old, "hooks": hooks, "lines": lines}
    errors = validate(new)
    if errors:
        raise PlanError("\n".join(errors))
    if new == old:
        return
    text = json.dumps(new, ensure_ascii=False, indent=2) + "\n"
    text.encode("utf-8")  # half an emoji cannot be written: refuse before touching anything
    shutil.copy2(path, path.with_name(path.name + ".bak"))
    _replace(path, text)


def estimate(script: dict, wpm: int = DEFAULT_WPM) -> dict:
    seconds = [round(len(text.split()) / wpm * 60, 1) for text in spoken_lines(script)]
    return {"lines": seconds, "total": round(sum(seconds), 1)}


def _line_label(number: int, text: str) -> str:
    words = text.split()
    return f'line {number} "{" ".join(words[:8])}{" …" if len(words) > 8 else ""}"'


def _requote(quote: str, line_text: str, said: list[str]) -> str | None:
    """The heard words that stand where `quote` stands in the script line ("forty seven" -> "47")."""
    from difflib import SequenceMatcher
    from .glossary import norm

    script_words = [norm(w) for w in line_text.split()]
    heard = [norm(w) for w in said]
    wanted = [norm(w) for w in quote.split() if norm(w)]
    start = next((i for i in range(len(script_words) - len(wanted) + 1)
                  if script_words[i:i + len(wanted)] == wanted), None) if wanted else None
    if start is None:
        return None
    end = start + len(wanted) - 1

    def heard_index(i: int, first: bool) -> int | None:
        for tag, i1, i2, j1, j2 in SequenceMatcher(None, script_words, heard, autojunk=False).get_opcodes():
            if i1 <= i < i2:
                if tag == "equal":
                    return j1 + (i - i1)
                if j2 > j1:  # replaced: the whole heard stretch stands for these script words
                    return j1 if first else j2 - 1
                return j1 if first else j1 - 1  # deleted: snap to the neighbours
        return None

    a, b = heard_index(start, True), heard_index(end, False)
    if a is None or b is None or b < a:
        return None
    return " ".join(said[a:b + 1])


def _heard_cue(cue: dict, line_text: str, said: list[str], label: str, warnings: list[str]) -> dict:
    """A copy of the cue whose quotes are the words the recording actually has."""
    import copy

    cue = copy.deepcopy(cue)
    holders = [cue] + [entry for entry in (cue.get("items") or cue.get("steps") or []) if isinstance(entry, dict)]
    for holder in holders:
        for key in ("at", "until"):
            if isinstance(holder.get(key), str):
                heard = _requote(holder[key], line_text, said)
                if heard:
                    holder[key] = heard
                else:
                    warnings.append(f'{label}: could not place "{holder[key]}" in what was heard; check that cue.')
    return cue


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
            cues.append(_heard_cue(cues_by_line[number - 1], text, said, _line_label(number, text), warnings))
        cursor = take["end"]
    if not keep:
        raise PlanError("None of the script was found in the recording.")
    plan = {"version": 1, "format": "explainer", "platform": script.get("platform", "tiktok"),
            "language": script.get("language", "en"), "keep": keep, "captions": {"key": []}, "cards": []}
    if cues:
        plan["explain"] = cues
    return plan, warnings
