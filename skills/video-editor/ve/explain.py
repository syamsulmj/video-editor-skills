"""Explain cues: animations that show what a speaker is explaining, timed to a quoted word.

A cue lives in a plan's (or a script line's) `explain` list. Until the HTML animation layer
exists, `to_cards` turns each cue into the nearest Pillow card so every machine gets a result.
"""
import re

TYPES = {
    "keyword": ["text"], "counter": ["from", "to"], "list": ["items"], "compare": ["before", "after"],
    "flow": ["steps"], "stat": ["value", "label"], "icons": ["items"], "image": ["src"],
}
LAYOUTS = ("overlay", "split", "cutaway")


def _quote(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_cue(cue: dict, label: str) -> list[str]:
    if not isinstance(cue, dict):
        return [f"{label} must be an object."]
    kind = cue.get("type")
    if kind not in TYPES:
        return [f"{label}: Unknown explain type {kind!r}. Choose from {', '.join(TYPES)}."]
    errors = []
    if not _quote(cue.get("at")):
        errors.append(f"{label}: {kind} needs an at quote.")
    missing = [key for key in TYPES[kind] if key not in cue]
    if missing:
        errors.append(f"{label}: {kind} is missing {', '.join(missing)}.")
    if "until" in cue and not _quote(cue["until"]):
        errors.append(f"{label}: until must be a quote.")
    if "layout" in cue and cue["layout"] not in LAYOUTS:
        errors.append(f"{label}: layout must be one of {', '.join(LAYOUTS)}.")
    if kind == "image" and cue.get("frame", "phone") != "phone":
        errors.append(f"{label}: image frame must be phone (or leave it out for a plain picture).")
    for key in ("items", "steps"):
        if key in TYPES[kind] and key in cue and (not isinstance(cue[key], list) or not cue[key]):
            errors.append(f"{label}: {key} must be a non-empty list.")
    return errors


def _entries(cue: dict) -> list[dict]:
    return cue.get("items") or cue.get("steps") or []


def shown_text(cue: dict) -> str:
    """Every piece of text the cue puts on screen, for the one-text-layer check."""
    kind = cue.get("type")
    if kind in ("list", "flow"):
        parts = [cue.get("title", "")] + [entry.get("text", "") for entry in _entries(cue)]
    elif kind == "icons":
        parts = [entry.get("label", "") for entry in _entries(cue)]
    elif kind == "compare":
        parts = [str(cue.get("before", "")), str(cue.get("after", ""))]
    elif kind == "image":
        parts = [cue.get("caption", "")]
    elif kind == "keyword":
        parts = [cue.get("text", "")]
    elif kind == "stat":
        parts = [str(cue.get("value", "")), cue.get("label", "")]
    elif kind == "counter":
        parts = [f"{cue.get('to', '')}{cue.get('unit', '')}"]
    else:
        parts = []
    return " ".join(part for part in parts if part)


def _rows(cue: dict) -> list[dict]:
    rows = []
    for number, entry in enumerate(_entries(cue), 1):
        row = {"icon": str(number), "name": entry["text"]}
        if "at" in entry:
            row["at"] = entry["at"]
        rows.append(row)
    return rows


def _card_icon(icon: str) -> str:
    """Cards draw emoji only: a Lucide name (letters, digits, dashes) becomes a dot."""
    return "•" if re.fullmatch(r"[a-z0-9-]+", icon or "") else icon


def _card(cue: dict) -> dict | None:
    kind, at = cue["type"], cue["at"]
    if kind == "keyword":
        return {"type": "headline", "at": at, "lines": [cue["text"]]}
    if kind == "stat":
        return {"type": "headline", "at": at, "lines": [f"**{cue['value']}**", cue["label"]]}
    if kind == "counter":
        return {"type": "pill", "at": at, "text": f"{cue['to']}{cue.get('unit', '')}"}
    if kind in ("list", "flow"):
        return {"type": "checklist", "at": at, "title": cue.get("title", ""), "rows": _rows(cue)}
    if kind == "compare":
        return {"type": "strike", "at": at, "from": cue["before"], "to": cue["after"]}
    if kind == "icons":
        return {"type": "tiles", "at": at, "title": "",
                "items": [{"icon": _card_icon(entry["icon"]), "name": entry["label"]} for entry in cue["items"]]}
    return None


def to_cards(cues: list[dict]) -> tuple[list[dict], list[str]]:
    """The nearest Pillow card for each cue. Layout is dropped: cards have one placement."""
    cards, warnings = [], []
    for cue in cues:
        card = _card(cue)
        if card is None:
            warnings.append(f'{cue["type"]} cue at "{cue["at"]}" needs the animation renderer; skipped.')
            continue
        if "until" in cue:
            card["until"] = cue["until"]
        cards.append(card)
    return cards, warnings
