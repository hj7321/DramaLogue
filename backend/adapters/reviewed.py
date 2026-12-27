"""Shared rules for reviewed English dialogue. Fetch and verification stay source-specific."""

from dataclasses import dataclass
import os
from typing import Protocol

from backend.adapters.dictionaries import LocalDictionaryProvider
from backend.adapters.providers import ProviderUnavailable
from backend.domain.analyzers import Match, match_word, normalize
from backend.domain.rights import permitted
from backend.models import ConfirmedTerm, Difficulty, Example, Rights


@dataclass(frozen=True)
class Cue:
    frame: str
    digest: str
    translation: str
    context: str


@dataclass(frozen=True)
class MatchedLine:
    frame: str
    text: str
    match: Match
    sense_verified: bool
    annotation: Cue | None


@dataclass(frozen=True)
class Expression:
    word: str
    meanings: tuple[str, ...]
    dictionary_ids: tuple[str, ...]
    frames: tuple[str, ...]
    level: Difficulty
    everyday: str
    difficulty: str

    @property
    def kind(self) -> str:
        return "idiom" if " " in self.word else "word"


# For a phrasal verb only a reviewed surface form may stand in for the headword.
# Never infer a match from the presence of one component in a sentence.
PHRASE_FORMS = {
    "be about to": ("was about to", "about to", "is about to", "are about to", "were about to"),
    "take care of": ("taken care of", "took care of", "takes care of", "taking care of"),
    "ask for": ("asked for", "asks for", "asking for"),
}


def _expression_key(word: str) -> str:
    # Phone keyboards often insert a curly apostrophe in contractions.
    return normalize(word).replace("’", "'")


def match_expression(item: Expression, text: str, word: str) -> Match | None:
    # Preserve offsets for highlighting while comparing both shapes of the apostrophe.
    text = text.replace("’", "'")
    if item.kind == "word":
        return match_word(text, _expression_key(word), "en")
    for form in (item.word, *PHRASE_FORMS.get(item.word, ())):
        match = match_word(text, form, "en")
        if match:
            return Match(match.spans, "exact" if _expression_key(word) == form else "inflected", match.analyzer)
    return None


def _dictionary_matches(item: Expression, candidates: list[dict]) -> list[dict]:
    return [candidate for key in item.dictionary_ids for candidate in candidates if candidate["id"] == key]


def _matches_sense(item: Expression, meaning: str) -> bool:
    def clean(value: str) -> str:
        return normalize(value).rstrip(".。").strip()

    if clean(meaning) in {clean(value) for value in item.meanings}:
        return True
    # Only accept definitions from reviewed sense IDs, never a client-supplied ID.
    candidates = LocalDictionaryProvider("en").lookup(item.word)["candidates"]
    return any(clean(meaning) == clean(entry["definition"]) for entry in _dictionary_matches(item, candidates))


class Transcript(Protocol):
    def read(self) -> tuple[dict[str, str], str]: ...


@dataclass(frozen=True)
class ReviewedSource:
    key: str
    work_id: str
    source_id: str
    name: str
    link_title: str
    url: str
    scope: str
    meaning_license: str
    meaning_license_url: str
    cues: tuple[Cue, ...]
    expressions: tuple[Expression, ...]
    transcript: Transcript
    configured: bool = True
    episode: int | None = None
    episode_title: str | None = None

    def asset_for(self, work: dict) -> dict | None:
        if work["id"] != self.work_id or work.get("original_language") != "en":
            return None
        return next((a for a in work.get("assets") or []
                     if a.get("work_id") == self.work_id and a.get("source_id") == self.source_id
                     and a.get("source_url") == self.url and a.get("language") == "en"
                     and a.get("kind") == "transcript" and a.get("episode") == self.episode
                     and a.get("episode_title") == self.episode_title), None)

    def example_id(self, frame: str) -> str:
        return f"{self.key}-en-{frame}"

    def reviewed_id(self, item: Expression) -> str:
        return f"{self.key}:{item.word}"

    def scope_counts(self) -> dict[str, int]:
        idioms = sum(item.kind == "idiom" for item in self.expressions)
        return {"lines": len(self.cues), "words": len(self.expressions) - idioms, "idioms": idioms}

    def expression_for(self, word: str) -> Expression | None:
        key = _expression_key(word)
        for item in self.expressions:
            if key == item.word or key in PHRASE_FORMS.get(item.word, ()):
                return item
        if " " in key:
            return None
        # Compare single headwords only, so e.g. "way" cannot select "by the way".
        return next((item for item in self.expressions
                     if item.kind == "word" and match_word(item.word, key, "en")), None)

    def preferred_id(self, item: Expression, candidates: list[dict] | None = None) -> str:
        if candidates is None:
            candidates = LocalDictionaryProvider("en").lookup(item.word)["candidates"]
        entries = _dictionary_matches(item, candidates)
        return entries[0]["id"] if entries and item.kind == "word" else self.reviewed_id(item)

    def add_reviewed_meanings(self, items: list[dict]) -> None:
        """Rank local senses before confirmation, without accessing the transcript."""
        for response in items:
            item = self.expression_for(response["word"])
            if not item:
                continue
            candidates = response["candidates"]
            preferred = self.preferred_id(item, candidates)
            if preferred == self.reviewed_id(item):
                candidates.insert(0, {
                    "id": preferred, "definition": item.meanings[0], "language": "ko",
                    "source": "DramaLogue · 작품 문맥 풀이", "source_url": self.url,
                    "license": self.meaning_license, "license_url": self.meaning_license_url, "lemma": item.word,
                    "lookup_type": "reviewed",
                })
                response["status"] = "available"
                response["total_candidates"] = response.get("total_candidates", len(candidates) - 1) + 1
            else:
                candidates.sort(key=lambda candidate: candidate["id"] != preferred)

    def _matched_lines(self, word: str, item: Expression | None, sense_matches: bool,
                       limit: int) -> tuple[list[MatchedLine], str]:
        """Default to reviewed frames only. Broader coverage requires a source-specific implementation."""
        if not item:
            return [], ""
        lines, checked_at = self.transcript.read()
        if not sense_matches:
            return [], checked_at
        results = []
        for cue in self.cues:
            if cue.frame not in item.frames:
                continue
            text = lines[cue.frame]
            match = match_expression(item, text, word)
            if match and len(text) <= limit:
                results.append(MatchedLine(cue.frame, text, match, True, cue))
        results.sort(key=lambda line: line.match.match_type != "exact")
        return results[:5], checked_at

    def find_examples(self, work: dict, term: ConfirmedTerm, rights: Rights) -> list[Example]:
        if not all(permitted(rights, action) for action in ("auto_access", "display_excerpt", "translate")):
            raise ProviderUnavailable("이 자료의 접근·표시·번역 권한을 확인하지 못했습니다.")
        item = self.expression_for(term.word)
        sense_matches = item is not None and _matches_sense(item, term.meaning)
        try:
            limit = min(240, int(os.getenv("DRAMALOGUE_EXCERPT_MAX_CHARS") or "240"))
        except ValueError as exc:
            raise ProviderUnavailable("발췌 길이 설정을 확인해야 합니다.") from exc
        lines, checked_at = self._matched_lines(term.word, item, sense_matches, limit)
        return [
            Example(
                id=self.example_id(line.frame), work_id=self.work_id, work_title=work["title"],
                original_title=work["original_title"], media_type=work["media_type"], countries=work["countries"],
                year=work.get("year"), episode=self.episode, episode_title=self.episode_title,
                language="en", kind="transcript", quote=line.text, segments=line.match.segments(line.text),
                match_type=line.match.match_type, sense_verified=line.sense_verified,
                meaning=term.meaning if line.sense_verified else "",
                explanation=line.annotation.translation if line.annotation else "",
                context=line.annotation.context if line.annotation else None,
                source_id=self.source_id, source_name=self.name,
                source_url=self.url, verified_at=checked_at, verification="source_verified", rights=rights,
            )
            for line in lines
        ]
