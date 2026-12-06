"""Match transcript quotes while preserving original word timing."""
from dataclasses import dataclass
from difflib import get_close_matches
import re
import unicodedata

Word = tuple[float, float, str]


@dataclass(frozen=True)
class Match:
    i0: int
    i1: int
    start: float
    end: float


class PhraseNotFound(ValueError):
    def __init__(self, phrase: str, suggestions: list[str]):
        self.phrase = phrase
        self.suggestions = suggestions
        closest = ", ".join(f'"{candidate}"' for candidate in suggestions)
        super().__init__(f'phrase "{phrase}" not found' + (f"; closest: {closest}" if closest else ""))


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text).casefold().replace("’", "'")
    text = re.sub(r"(?<!\w)'|'(?!\w)", " ", text)
    return " ".join(re.sub(r"[^\w']+", " ", text).split())


def _occurrences(words: list[Word], phrase: str, after: float):
    query = normalise(phrase).split()
    if not query:
        raise ValueError("Enter a phrase with at least one word.")
    tokens = [(token, i) for i, word in enumerate(words) for token in normalise(word[2]).split()]
    size = len(query)
    for start in range(len(tokens) - size + 1):
        group = tokens[start:start + size]
        i0, i1 = group[0][1], group[-1][1]
        if words[i0][0] >= after and [token for token, _ in group] == query:
            yield Match(i0, i1, words[i0][0], words[i1][1])


def find(words: list[Word], phrase: str, after: float = 0.0, nth: int = 1) -> Match:
    if not isinstance(nth, int) or isinstance(nth, bool) or nth < 1:
        raise ValueError("Phrase occurrence must be a positive integer.")
    for number, match in enumerate(_occurrences(words, phrase, after), 1):
        if number == nth:
            return match
    size = len(normalise(phrase).split())
    candidates = {
        normalise(" ".join(word[2] for word in words[i:i + size]))
        for i in range(len(words) - size + 1)
    }
    raise PhraseNotFound(phrase, get_close_matches(normalise(phrase), sorted(candidates), n=3, cutoff=0.0))


def count(words: list[Word], phrase: str) -> int:
    return sum(1 for _ in _occurrences(words, phrase, float("-inf")))
