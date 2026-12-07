"""Brand spelling for captions. Whisper hears names wrongly ("Urus Jan"); the glossary is the truth."""
import re


def norm(word: str) -> str:
    return re.sub(r"[^\w]+", "", word, flags=re.UNICODE).casefold()


def apply_words(words: list[dict], glossary: dict[str, str]) -> list[dict]:
    """Replace heard word runs with the brand spelling. Words are {w, start, end}; times are merged."""
    rules = sorted(((tuple(norm(p) for p in key.split() if norm(p)), value) for key, value in glossary.items()),
                   key=lambda rule: -len(rule[0]))
    rules = [(key, value) for key, value in rules if key]
    out, i = [], 0
    while i < len(words):
        for key, value in rules:
            run = words[i:i + len(key)]
            if len(run) == len(key) and tuple(norm(w["w"]) for w in run) == key:
                tail = re.search(r"[^\w]+$", run[-1]["w"])
                out.append({**run[0], "w": value + (tail.group(0) if tail else ""), "end": run[-1]["end"]})
                i += len(key)
                break
        else:
            out.append(words[i])
            i += 1
    return out


def apply_text(text: str, glossary: dict[str, str]) -> str:
    """Same rule on plain text."""
    words = [{"w": w, "start": 0, "end": 0} for w in text.split()]
    return " ".join(w["w"] for w in apply_words(words, glossary))
