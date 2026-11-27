"""Match actual source spans; lemma matches never substitute synonyms."""

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache, wraps
from threading import RLock


@dataclass(frozen=True)
class Match:
    spans: tuple[tuple[int, int], ...]
    match_type: str
    analyzer: str

    def segments(self, text: str) -> list[dict]:
        output = []
        start = 0
        for left, right in self.spans:
            if left > start:
                output.append({"text": text[start:left], "match": False})
            output.append({"text": text[left:right], "match": True})
            start = right
        if start < len(text):
            output.append({"text": text[start:], "match": False})
        return output


def normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold().strip()


def _merge(spans: list[tuple[int, int]]) -> tuple[tuple[int, int], ...]:
    output: list[tuple[int, int]] = []
    for start, end in sorted(set(spans)):
        if end <= start:
            continue
        if output and start < output[-1][1]:
            output[-1] = (output[-1][0], max(output[-1][1], end))
        else:
            output.append((start, end))
    return tuple(output)


_initialization_lock = RLock()


def _serialized_loader(loader):
    @wraps(loader)
    def load():
        # The lock must surround the cache lookup: lru_cache alone permits
        # duplicate cold starts when multiple request threads miss together.
        with _initialization_lock:
            return loader()
    return load


@_serialized_loader
@lru_cache(maxsize=1)
def _english_lemma():
    try:
        from lemminflect import getAllLemmas

        return getAllLemmas
    except ImportError:
        return None


@_serialized_loader
@lru_cache(maxsize=1)
def _japanese():
    try:
        from sudachipy import dictionary

        return _SerializedTokenizer(dictionary.Dictionary().create())
    except (ImportError, ModuleNotFoundError, OSError):
        return None


class _SerializedTokenizer:
    """Serialize mutable tokenizers, including their first lazy analysis."""

    def __init__(self, tokenizer):
        self.tokenizer = tokenizer
        self.lock = RLock()

    def tokenize(self, text):
        with self.lock:
            return list(self.tokenizer.tokenize(text))


@_serialized_loader
@lru_cache(maxsize=1)
def _korean():
    try:
        from kiwipiepy import Kiwi

        # The pinned 0.24 model package ships cong, not the removed knlm files.
        return _SerializedTokenizer(Kiwi(num_workers=1, model_type="cong"))
    except (ImportError, ModuleNotFoundError, OSError):
        return None


def analyzer_status(language: str) -> str:
    loaders = {"en": _english_lemma, "ja": _japanese, "ko": _korean}
    return "ready" if loaders[language]() is not None else "unavailable"


def _en_match(text: str, word: str) -> Match | None:
    tokens = list(re.finditer(r"[^\W\d_]+(?:['’\-][^\W\d_]+)*", text, re.UNICODE))
    exact = [(token.start(), token.end()) for token in tokens if normalize(token.group()) == normalize(word)]
    if exact:
        return Match(_merge(exact), "exact", "english-token")
    if " " in word:
        phrase = re.compile(r"(?<!\w)" + re.escape(word) + r"(?!\w)", re.IGNORECASE)
        spans = [(item.start(), item.end()) for item in phrase.finditer(text)]
        return Match(_merge(spans), "exact", "english-token") if spans else None
    lemma = _english_lemma()
    if lemma is None:
        return None

    def forms(value: str):
        return {(pos, normalize(form)) for pos, values in lemma(normalize(value)).items() for form in values}

    target = forms(word)
    spans = [(token.start(), token.end()) for token in tokens if target.intersection(forms(token.group()))]
    return Match(_merge(spans), "inflected", "LemmInflect") if spans else None


def _ja_match(text: str, word: str) -> Match | None:
    tokenizer = _japanese()
    if tokenizer is None:
        # CJK substring matches without token boundaries would create false positives.
        return None
    tokens = list(tokenizer.tokenize(text))
    target = list(tokenizer.tokenize(word))
    if not target:
        return None
    spans: list[tuple[int, int]] = []
    exact_spans: list[tuple[int, int]] = []
    target_surface = normalize(word)
    target_lemmas = tuple(normalize(t.dictionary_form()) for t in target)
    for i in range(len(tokens)):
        window = tokens[i : i + len(target)]
        if len(window) != len(target):
            continue
        start, end = window[0].begin(), window[-1].end()
        if normalize(text[start:end]) == target_surface:
            exact_spans.append((start, end))
        elif tuple(normalize(t.dictionary_form()) for t in window) == target_lemmas:
            # Include contiguous auxiliary inflections; never swallow unrelated nouns/particles.
            if len(target) == 1 and window[0].part_of_speech()[0] in {"動詞", "形容詞"}:
                for following in tokens[i + 1 :]:
                    if following.begin() != end or following.part_of_speech()[0] != "助動詞":
                        break
                    end = following.end()
            spans.append((start, end))
    if exact_spans:
        return Match(_merge(exact_spans), "exact", "SudachiPy")
    return Match(_merge(spans), "inflected", "SudachiPy") if spans else None


def _ko_match(text: str, word: str) -> Match | None:
    kiwi = _korean()
    if kiwi is None:
        return None
    tokens = kiwi.tokenize(text)
    target_tokens = kiwi.tokenize(word)
    lexical = [token for token in target_tokens if not token.tag.startswith(("E", "J", "S"))]
    if not lexical:
        return None
    target = [(normalize(token.form), token.tag.split("-")[0]) for token in lexical]
    spans = []
    exact_spans = []
    for i in range(len(tokens)):
        window = tokens[i : i + len(target)]
        if len(window) != len(target):
            continue
        values = [(normalize(token.form), token.tag.split("-")[0]) for token in window]
        if values != target:
            continue
        start = min(token.start for token in window)
        end = max(token.start + token.len for token in window)
        # Verbal endings can overlap stem offsets, especially contractions.
        if window[-1].tag.startswith(("V", "XSV", "XSA")):
            for following in tokens[i + len(target) :]:
                if not following.tag.startswith("E") or following.start > end:
                    break
                end = max(end, following.start + following.len)
        if end <= start:
            continue
        if normalize(text[start:end]) == normalize(word):
            exact_spans.append((start, end))
        else:
            spans.append((start, end))
    if exact_spans:
        return Match(_merge(exact_spans), "exact", "Kiwi")
    return Match(_merge(spans), "inflected", "Kiwi") if spans else None


def match_word(text: str, word: str, language: str) -> Match | None:
    if not text or not word.strip():
        return None
    if language == "en":
        return _en_match(text, word)
    if language == "ja":
        return _ja_match(text, word)
    if language == "ko":
        return _ko_match(text, word)
    raise ValueError("지원하지 않는 학습 언어입니다.")
