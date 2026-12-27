"""Match English in one verified VOA turn, keeping offsets in the original text."""

import re
from typing import NamedTuple

from backend.domain.analyzers import Match, _english_lemma, normalize


# Treat a hyphen like a space, but keep other punctuation as a token. In
# particular, adjacent words in separate sentences cannot form a phrasal verb.
_TOKEN = re.compile(r"\w+(?:['’‘]\w+)*|[^\s\-‐‑]")
_APOSTROPHES = str.maketrans("’‘", "''")


class _Token(NamedTuple):
    value: str
    start: int
    end: int


def _tokens(text: str) -> list[_Token]:
    return [_Token(normalize(item[0]).translate(_APOSTROPHES), *item.span())
            for item in _TOKEN.finditer(text)]


def _expand(value: str) -> tuple[str, ...]:
    if value == "cannot":
        return "can", "not"
    if value.endswith("n't"):
        stem = value[:-3]
        return {"ca": "can", "wo": "will", "sha": "shall"}.get(stem, stem), "not"
    stem, _, suffix = value.rpartition("'")
    if stem:
        auxiliary = {"m": "am", "re": "are", "ve": "have", "ll": "will"}.get(suffix)
        if auxiliary:
            return stem, auxiliary
        if suffix == "s" and stem in {"he", "she", "it", "that", "what", "who", "where", "there", "here"}:
            return stem, "is"
    return (value,)


def _expanded(tokens: list[_Token]) -> list[_Token]:
    # Both parts point to the same original token, including the apostrophe.
    return [_Token(part, token.start, token.end) for token in tokens for part in _expand(token.value)]


def _spans(tokens: list[_Token], target: list[_Token], *, inflect: bool) -> tuple[tuple[int, int], ...]:
    lemma = _english_lemma() if inflect else None
    forms = {}

    def lemmas(value: str):
        if value not in forms:
            forms[value] = {(pos, root) for pos, roots in lemma(value).items() for root in roots}
        return forms[value]

    def matches(actual: str, wanted: str) -> bool:
        if actual == wanted:
            return True
        if not inflect:
            return False
        if actual.endswith("'s") and actual != "let's":
            actual = actual[:-2]
            if actual == wanted:
                return True
        return bool(lemma and actual.isalpha() and wanted.isalpha()
                    and not lemmas(wanted).isdisjoint(lemmas(actual)))

    spans = []
    for i in range(len(tokens) - len(target) + 1):
        first, last = tokens[i], tokens[i + len(target) - 1]
        if spans and first.start < spans[-1][1]:
            continue
        # Don't highlight "can't" for "can" or "I’m" for "I".
        if i + len(target) < len(tokens) and last.end == tokens[i + len(target)].end:
            continue
        if all(matches(tokens[i + j].value, part.value) for j, part in enumerate(target)):
            spans.append((first.start, last.end))
    return tuple(spans)


def find_match(text: str, word: str) -> Match | None:
    """Prefer literal occurrences, then try contiguous grammatical variants."""
    target = _tokens(word.strip().strip('.,!?…"“”'))
    if not any(token.value[0].isalnum() for token in target):
        return None
    tokens = _tokens(text)
    spans = _spans(tokens, target, inflect=False)
    if spans:
        return Match(spans, "exact", "english-token")
    spans = _spans(_expanded(tokens), _expanded(target), inflect=True)
    return Match(spans, "inflected", "english-token") if spans else None


def excerpt(text: str, match: Match, limit: int) -> tuple[str, Match] | None:
    """Center a contiguous excerpt on the first whole occurrence that fits."""
    anchor = next(((a, b) for a, b in match.spans if b - a <= limit), None)
    if anchor is None:
        return None
    if len(text) <= limit:
        return text, match
    left, right = anchor
    start = max(0, min((left + right - limit) // 2, len(text) - limit))
    end = start + limit
    if start and not text[start - 1].isspace():
        while start < left and not text[start].isspace():
            start += 1
    if end < len(text) and not text[end].isspace():
        while end > right and not text[end - 1].isspace():
            end -= 1
    while start < left and text[start].isspace():
        start += 1
    while end > right and text[end - 1].isspace():
        end -= 1
    spans = tuple((a - start, b - start) for a, b in match.spans if start <= a and b <= end)
    return text[start:end], Match(spans, match.match_type, match.analyzer)
