"""Version 1 edit plans use quoted transcript ranges.

Required keys are version, format and keep. Optional keys include platform,
language, hook, captions and cards. Each keep entry has either say, or from
and to. An nth occurrence and a moved flag can qualify the entry.
"""
import json
import re
from pathlib import Path

from . import explain, phrases

FORMATS = ("talking-head", "promo", "listicle", "room-tour", "explainer")
CARD_REQUIRED = {
    "hook": ["lines"], "headline": ["lines"], "strike": ["from", "to"], "pill": ["text"],
    "tiles": ["title", "items"], "bars": ["title", "rows"], "checklist": ["title", "rows"], "cta": ["name"],
}


class PlanError(ValueError):
    """The edit plan needs a correction before it can render."""


def load_plan(path: str) -> dict:
    try:
        plan = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PlanError(f"{path}: {exc.msg} on line {exc.lineno}, column {exc.colno}.") from exc
    except (ValueError, OSError) as exc:
        raise PlanError(f"Could not read {path}: {exc}") from exc
    errors = validate(plan)
    if errors:
        raise PlanError("\n".join(errors))
    return plan


def _text(value):
    return isinstance(value, str) and bool(phrases.normalise(value))


def _validate_range(entry, index):
    label = f"keep entry {index}"
    if not isinstance(entry, dict):
        return [f"{label} must be an object."]
    errors = []
    keys = ("say",) if "say" in entry else ("from", "to")
    if any(not _text(entry.get(key)) for key in keys):
        errors.append(f"{label} needs a say quote or both from and to quotes.")
    if "say" in entry and ("from" in entry or "to" in entry):
        errors.append(f"{label} mixes say and from/to.")
    if type(entry.get("nth", 1)) is not int or entry.get("nth", 1) < 1:
        errors.append(f"{label} nth must be a positive integer.")
    if not isinstance(entry.get("moved", False), bool):
        errors.append(f"{label} moved must be true or false.")
    return errors


def validate(plan: dict) -> list[str]:
    if not isinstance(plan, dict):
        return ["The plan must be a JSON object."]
    errors = []
    if type(plan.get("version")) is not int or plan["version"] != 1:
        errors.append("version must be 1.")
    if plan.get("format") not in FORMATS:
        errors.append(f"Unknown format {plan.get('format')!r}. Choose from {', '.join(FORMATS)}.")
    keep = plan.get("keep")
    if not isinstance(keep, list) or not keep:
        errors.append("keep must be a non-empty list of quoted ranges.")
    else:
        for index, entry in enumerate(keep, 1):
            errors.extend(_validate_range(entry, index))
    hook = plan.get("hook")
    if hook is not None and (
        not isinstance(hook, dict) or not isinstance(hook.get("text"), list)
        or not hook["text"] or any(not isinstance(line, str) for line in hook["text"])
        or not _text(hook.get("until"))
    ):
        errors.append("hook needs a text list and an until quote.")
    if not isinstance(plan.get("captions", {}), dict):
        errors.append("captions must be an object.")
    cards = plan.get("cards", [])
    if not isinstance(cards, list) and cards != "glass":
        errors.append("cards must be a list or glass.")
    for card in cards if isinstance(cards, list) else ():
        kind = card.get("type") if isinstance(card, dict) else None
        if not isinstance(kind, str) or kind not in CARD_REQUIRED:
            errors.append(f"Unknown card type {kind!r}.")
            continue
        missing = [key for key in CARD_REQUIRED[kind] if key not in card]
        if missing:
            errors.append(f"{kind} card is missing {', '.join(missing)}.")
    cues = plan.get("explain", [])
    if not isinstance(cues, list):
        errors.append("explain must be a list.")
    else:
        for index, cue in enumerate(cues, 1):
            errors.extend(explain.validate_cue(cue, f"explain {index}"))
    return errors


def _match(words, quote, after=0.0, nth=1):
    try:
        return phrases.find(words, quote, after, nth)
    except ValueError as exc:
        raise PlanError(str(exc)) from exc


def resolve_cuts(plan: dict, words: list[phrases.Word]) -> tuple[list[tuple[float, float]], list[str]]:
    errors = validate(plan)
    if errors:
        raise PlanError("\n".join(errors))
    ranges = []
    labels = []
    warnings = []
    cursor = 0.0

    def select(quote, after, nth=None):
        result = _match(words, quote, after, nth or 1)
        times = phrases.count(words, quote) if nth is None else 0
        if times > 1:
            warnings.append(f'phrase "{quote}" occurs {times} times; used the first one after {after:.2f}s')
        return result

    for entry in plan["keep"]:
        moved = entry.get("moved", False)
        start_quote = entry.get("say") or entry["from"]
        first = select(start_quote, 0.0 if moved else cursor, entry.get("nth"))
        last = first if "say" in entry else select(entry["to"], first.start)
        label = start_quote if "say" in entry else f'{start_quote} through {entry["to"]}'
        if first.start >= last.end:
            raise PlanError(f'Quote "{label}" resolves to an empty range.')
        for (start, end), previous in zip(ranges, labels):
            if first.start < end and last.end > start:
                raise PlanError(f'Quotes "{label}" and "{previous}" overlap.')
        ranges.append((first.start, last.end))
        labels.append(label)
        if not moved:
            cursor = last.end
    return ranges, warnings


def _caption_indices(words, quotes):
    indices = set()
    for quote in quotes:
        for nth in range(1, phrases.count(words, quote) + 1):
            match = _match(words, quote, nth=nth)
            indices.update(range(match.i0, match.i1 + 1))
    return sorted(indices)


def build_chunks(words: list[phrases.Word], captions: dict, language: dict) -> dict:
    chunks = []
    line = []
    for index, (start, _, text) in enumerate(words):
        if line:
            _, previous_end, previous_word = words[line[-1]]
            short = len(line) == 3 and all(
                len(phrases.normalise(words[i][2])) <= 4 for i in [*line, index]
            )
            if previous_word.rstrip().endswith((",", ".", "?", "!", ";")) or (
                start - previous_end > .35 or (len(line) >= 3 and not short)
            ):
                chunks.append(line)
                line = []
        line.append(index)
    if line:
        chunks.append(line)

    fixes = {phrases.normalise(word): replacement for word, replacement in captions.get("fix", {}).items()}
    fillers = {phrases.normalise(word) for word in language.get("fillers", [])}
    normalized = [phrases.normalise(word[2]) for word in words]
    return {
        "chunks": chunks,
        "fix": {str(i): fixes[word] for i, word in enumerate(normalized) if word in fixes},
        "skip": [i for i, word in enumerate(normalized) if word in fillers],
        "key": _caption_indices(words, captions.get("key", [])),
        "ital": _caption_indices(words, captions.get("emphasis", [])),
        "style": captions.get("style", "subtitle"),
    }


def _scene_fields(value, words, start, scene=False):
    if isinstance(value, list):
        return [_scene_fields(item, words, start) for item in value]
    if not isinstance(value, dict):
        return value
    fields = {}
    for key, item in value.items():
        if key == "at":
            fields["t0" if scene else "t"] = start if scene else _match(words, item, start).start
        elif key == "until" and scene:
            fields["t1"] = _match(words, item, start).end
        elif key.endswith("_at"):
            fields[key[:-3] + "_t"] = _match(words, item, start).start
        else:
            fields[key] = _scene_fields(item, words, start)
    return fields


def _hook_lines(lines):
    color_used = False
    result = []
    for line in lines:
        parts = []
        for token in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", line):
            if not token.strip():
                continue
            bold = token.startswith("**") and token.endswith("**")
            italic = not bold and token.startswith("*") and token.endswith("*")
            part = {"text": token.strip("* ").strip(), "style": "serif" if italic else "sans"}
            if bold and not color_used:
                part["color"] = "orange"
                color_used = True
            if part["text"]:
                parts.append(part)
        if parts:
            result.append(parts)
    return result


def build_scenes(plan_cards: list[dict] | str, hook: dict | None, words: list[phrases.Word],
                 hold: float = 2.5) -> dict:
    scenes = []
    output = {"scenes": scenes}
    if plan_cards == "glass":
        output["cards"] = "glass"
        plan_cards = []
    if hook:
        lines = _hook_lines(hook["text"])
        if not lines:
            raise PlanError("The hook needs visible text.")
        scenes.append({"type": "hook", "t1": _match(words, hook["until"]).end, "lines": lines})
    cursor = 0.0
    for card in plan_cards:
        start = _match(words, card["at"], cursor).start if "at" in card else cursor
        scene = _scene_fields(card, words, start, scene=True)
        if scene.get("type") in ("hook", "headline") and all(isinstance(line, str) for line in scene["lines"]):
            scene["lines"] = _hook_lines(scene["lines"])  # plain text with **bold** and *italic*
        scene.setdefault("t0", start)
        scene.setdefault("t1", start + hold)
        if scene["t1"] <= start:
            raise PlanError(f'{card["type"]} card must end after it starts.')
        scenes.append(scene)
        cursor = start
    scenes.sort(key=lambda scene: scene.get("t0", -0.35))
    return output
