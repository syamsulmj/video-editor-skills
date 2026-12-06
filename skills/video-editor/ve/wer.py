"""Word error rate for evaluating a transcript against a reference."""
import re
import unicodedata


def tokens(text: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", unicodedata.normalize("NFC", text).casefold())


def wer(reference: str, hypothesis: str) -> float:
    source, guessed = tokens(reference), tokens(hypothesis)
    previous = list(range(len(guessed) + 1))
    for i, word in enumerate(source, 1):
        current = [i]
        for j, prediction in enumerate(guessed, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (word != prediction)))
        previous = current
    return previous[-1] / max(len(source), 1)
