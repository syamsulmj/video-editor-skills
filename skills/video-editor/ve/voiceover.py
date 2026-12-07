"""Voiceover for a promo: a script with tone notes, then take picking, trimming and timing from a phone recording."""
from difflib import SequenceMatcher
import json
from pathlib import Path
import re

from . import glossary

LEAD, TAIL, BREATH = 0.25, 0.5, 0.25
FILLERS = {"um", "uh", "er", "erm", "hmm", "ah", "eh", "emm", "err"}
MIN_RATIO = 0.62

TONE = {
    "en": {"hook": "fast, urgent, a little stressed", "problem": "tired and flat, like the 10th time today",
           "reveal": "smile, lift the energy, a short pause before the name", "feature": "clear, friendly, steady",
           "relief": "relaxed, warm, slow down", "endcard": "confident, unhurried, pause before the web address"},
    "ms": {"hook": "laju, mendesak, sikit stress", "problem": "penat dan mendatar, macam kali ke-10 hari ni",
           "reveal": "senyum, naikkan tenaga, berhenti sekejap sebelum sebut nama", "feature": "jelas, mesra, stabil",
           "relief": "santai, hangat, perlahankan", "endcard": "yakin, tak tergesa-gesa, berhenti sebelum sebut alamat web"},
}


def lines_of(plan: dict) -> list[dict]:
    """The spoken lines in plan order: {scene, type, text}."""
    return [{"scene": i, "type": s["type"], "text": s["say"].replace("*", "")}
            for i, s in enumerate(plan["scenes"]) if s.get("say")]


def write_script(plan: dict, language: str = "en") -> str:
    lines = lines_of(plan)
    if not lines:
        raise ValueError('The plan has no spoken lines. Add a "say" to the scenes first.')
    tone = TONE.get(language, TONE["en"])
    out = ["# Voiceover script", "",
           "Read each line on its own, in this order. Say each line twice so there is a spare take. Pause a breath between lines.", ""]
    if language not in TONE:
        out += [f"(Tone notes are in English; the lines stay in {language}.)", ""]
    for n, line in enumerate(lines, 1):
        words = len(line["text"].split())
        long = f"  ← long ({words} words): consider cutting" if words > 9 else ""
        out += [f"{n}. {line['text']}{long}", f"   Tone: {tone[line['type']]}", ""]
    return "\n".join(out)


# ---- matching -------------------------------------------------------------------------------------

def _tokens(text: str) -> list[str]:
    return [t for t in (glossary.norm(w) for w in text.split()) if t]


def find_takes(line_text: str, words: list[dict]) -> list[dict]:
    """Every place in the recording that sounds like this line, best first by quality (not by time)."""
    want = _tokens(line_text)
    if not want:
        return []
    heard = [glossary.norm(w["w"]) for w in words]
    target = " ".join(want)
    found = []
    for s in range(len(words)):
        for size in {max(1, len(want) - 1), len(want), len(want) + 1}:
            if s + size > len(words):
                continue
            window = [h for h in heard[s:s + size]]
            ratio = SequenceMatcher(None, target, " ".join(window)).ratio()
            if ratio >= MIN_RATIO and window[0] and window[-1]:
                found.append((ratio, s, s + size))
    found.sort(key=lambda c: -c[0])
    taken, picked = set(), []
    for ratio, a, b in found:
        span = set(range(a, b))
        if span & taken:
            continue
        taken |= span
        inside = words[a:b]
        fillers = sum(1 for w in inside if glossary.norm(w["w"]) in FILLERS)
        gaps = sum(1 for x, y in zip(inside, inside[1:]) if y["start"] - x["end"] > 0.8)
        picked.append({"first": a, "last": b - 1, "ratio": round(ratio, 3), "fillers": fillers, "long_gaps": gaps,
                       "start": inside[0]["start"], "end": inside[-1]["end"]})
    picked.sort(key=lambda c: c["start"])
    for n, c in enumerate(picked):  # later takes win ties: people repeat until it is right
        c["score"] = round(c["ratio"] - 0.1 * c["fillers"] - 0.05 * c["long_gaps"] + 0.01 * n, 3)
    return picked


def choose(takes: list[dict], wanted: int | None = None) -> dict | None:
    if not takes:
        return None
    if wanted:
        if not 1 <= wanted <= len(takes):
            raise ValueError(f"Take {wanted} does not exist. This line has {len(takes)} take(s).")
        return takes[wanted - 1]
    return max(takes, key=lambda c: c["score"])


# ---- trimming -------------------------------------------------------------------------------------

def plan_segments(words: list[dict], first: int, last: int, before: float, after: float,
                  pad: float = 0.12, breath: float = BREATH, long_gap: float = 0.6) -> list[tuple[float, float]]:
    """Source ranges to keep for one line. Never cuts inside a word: every cut is inside a silence.
    Pauses longer than `long_gap` inside the line shrink to one breath. `before` and `after` are the end of the
    previous word and the start of the next word in the recording; padding stops halfway into those silences."""
    start = max(words[first]["start"] - pad, (before + words[first]["start"]) / 2)
    end = min(words[last]["end"] + pad, (after + words[last]["end"]) / 2)
    pieces, cur = [], start
    for i in range(first, last):
        gap = words[i + 1]["start"] - words[i]["end"]
        if gap > long_gap:
            pieces.append((cur, words[i]["end"] + breath / 2))
            cur = words[i + 1]["start"] - breath / 2
    pieces.append((cur, end))
    return pieces


def build_timing(plan: dict, placed: dict[int, dict]) -> tuple[list[dict], float]:
    """Scene times for the assembled voice. `placed` maps scene index to {length, words (already shifted)}.
    Each spoken scene is: lead breath, the line, tail breath. Silent scenes keep their plan duration."""
    from .motion import SCENE_TYPES
    t, scenes = 0.0, []
    for i, scene in enumerate(plan["scenes"]):
        if i in placed:
            length = placed[i]["length"]
            dur = max(2.0, LEAD + length + TAIL)
            scenes.append({"start": round(t, 3), "end": round(t + dur, 3), "line_at": round(t + LEAD, 3), "length": length})
        else:
            dur = float(scene.get("dur", SCENE_TYPES[scene["type"]]["dur"]))
            scenes.append({"start": round(t, 3), "end": round(t + dur, 3)})
        t += dur
    return scenes, t


def neighbours(words: list[dict], first: int, last: int, total: float) -> tuple[float, float]:
    before = words[first - 1]["end"] if first > 0 else 0.0
    after = words[last + 1]["start"] if last + 1 < len(words) else total
    return before, after


def assemble(np, audio, sr: int, plan: dict, words: list[dict], chosen: dict[int, dict], total: float) -> tuple[object, dict]:
    """Cut the chosen takes out of the recording and lay them on a new track. Returns (samples, timing.json data)."""
    fade = int(0.008 * sr)
    pieces_by_scene, placed = {}, {}
    for scene, take in chosen.items():
        before, after = neighbours(words, take["first"], take["last"], total)
        pieces = plan_segments(words, take["first"], take["last"], before, after)
        pieces_by_scene[scene] = pieces
        shifted = []
        length = 0.0
        for a, b in pieces:
            for w in words[take["first"]:take["last"] + 1]:
                if a - 1e-6 <= w["start"] and w["end"] <= b + 1e-6:
                    shifted.append({"w": w["w"], "start": length + w["start"] - a, "end": length + w["end"] - a})
            length += b - a
        placed[scene] = {"length": round(length, 3), "words": shifted}
    scenes, total_len = build_timing(plan, placed)
    track = np.zeros(int(sr * (total_len + 0.3)))
    for scene, pieces in pieces_by_scene.items():
        pos = int(sr * scenes[scene]["line_at"])
        for a, b in pieces:
            part = audio[int(a * sr):int(b * sr)].copy()
            n = min(fade, len(part) // 2)
            if n:
                part[:n] *= np.linspace(0, 1, n); part[-n:] *= np.linspace(1, 0, n)
            track[pos:pos + len(part)] += part[:max(0, len(track) - pos)]
            pos += len(part)
        line_at = scenes[scene]["line_at"]
        scenes[scene]["words"] = [{"w": w["w"], "start": round(line_at + w["start"], 3), "end": round(line_at + w["end"], 3)}
                                  for w in placed[scene]["words"]]
    return track, {"scenes": scenes}


def import_recording(np, audio, sr: int, plan: dict, words: list[dict], gloss: dict, takes_wanted: dict[int, int] | None = None):
    """Match the script to the recording. Returns (track, timing, report)."""
    words = glossary.apply_words(words, gloss)
    total = len(audio) / sr
    chosen, report = {}, []
    for n, line in enumerate(lines_of(plan), 1):
        takes = find_takes(line["text"], words)
        take = choose(takes, (takes_wanted or {}).get(n))
        entry = {"line": n, "scene": line["scene"], "text": line["text"], "takes_found": len(takes)}
        if take:
            chosen[line["scene"]] = take
            entry |= {"chosen_take": takes.index(take) + 1, "ratio": take["ratio"], "at": [take["start"], take["end"]],
                      "weak": take["ratio"] < 0.8}
        else:
            entry["missing"] = True
        report.append(entry)
    track, timing = assemble(np, audio, sr, plan, words, chosen, total)
    return track, timing, report
