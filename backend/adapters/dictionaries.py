"""Licensed dictionaries can be loaded explicitly; absence is never concealed."""

import json
from functools import lru_cache
from pathlib import Path

from backend.data_files import read_snapshot, snapshot_path
from backend.domain.analyzers import _english_lemma, _japanese, _korean, match_word, normalize
from backend.domain.demo import ENGLISH_DEMO_MEANINGS, SENSES

ROOT = Path(__file__).resolve().parents[2]


def demo_word_key(language: str, word: str) -> str | None:
    for candidate in SENSES[language]:
        if normalize(candidate) == normalize(word) or match_word(word, candidate, language):
            return candidate
    return None


def demo_sense_id(language: str, word: str, meaning: str) -> str | None:
    key = demo_word_key(language, word)
    if key is None:
        return None
    normalized_meaning = normalize(meaning)
    for sense_id, definition, accepted in SENSES[language][key]:
        if normalized_meaning in {normalize(item) for item in [definition, ENGLISH_DEMO_MEANINGS[sense_id], *accepted]}:
            return sense_id
    return None


@lru_cache(maxsize=3)
def _load_dictionary(path: str, modified: int, size: int) -> dict | None:
    """The signature invalidates the parsed dictionary without per-word disk reads."""
    try:
        payload = read_snapshot(Path(path))
        if not isinstance(payload, dict) or not isinstance(payload.get("entries"), dict):
            return None
        if not all(isinstance(payload.get(key), str) and payload[key].strip()
                   for key in ("license", "source", "source_url")):
            return None
        return payload
    except (EOFError, OSError, json.JSONDecodeError, UnicodeError):
        return None


def _lemmas(word: str, language: str) -> list[str]:
    """Only inflection analysis, never synonym, spelling or translation expansion."""
    if any(character.isspace() for character in word.strip()):
        return []
    try:
        if language == "en":
            analyzer = _english_lemma()
            return sorted({normalize(form) for forms in analyzer(word).values() for form in forms}) if analyzer else []
        if language == "ja":
            analyzer = _japanese()
            tokens = list(analyzer.tokenize(word)) if analyzer else []
            if tokens and all(t.part_of_speech()[0] in {"助動詞", "助詞"} for t in tokens[1:]):
                return [normalize(tokens[0].dictionary_form())]
        if language == "ko":
            analyzer = _korean()
            tokens = analyzer.tokenize(word) if analyzer else []
            lexical = [token for token in tokens if not token.tag.startswith(("E", "J", "S"))]
            if len(lexical) == 1:
                head = lexical[0]
                return [normalize(head.form + ("다" if head.tag.startswith(("VV", "VA", "VX", "VCP", "VCN")) else ""))]
            if len(lexical) == 2 and lexical[0].tag.startswith("N") and lexical[1].tag in {"XSV", "XSA"}:
                return [normalize(lexical[0].form + lexical[1].form + "다")]
    except (ImportError, OSError, ValueError, RuntimeError):
        return []
    return []


class LocalDictionaryProvider:
    """Importer-owned normalized text only; licenses remain attached to every sense.

    Expected file: {"license": str, "source": str, "source_url": str,
       "entries": {"word": [{"id": str,"definition":str,"language":str}]}}.
    Only an explicitly prepared licensed file enables this adapter. It does not
    download dictionaries or reuse a key merely because one exists in the OS.
    """

    def __init__(self, language: str, directory: Path | None = None):
        self.path = (directory or ROOT / "data" / "dictionaries") / f"{language}.json"
        self.language = language

    def status(self) -> str:
        payload = self._payload()
        if payload is not None:
            return f"연결됨 · 한국어 풀이 · 표제어 {len(payload['entries']):,}개 · 부분 사전"
        return "미연결 · 뜻을 직접 입력할 수 있습니다"

    def _payload(self) -> dict | None:
        try:
            path = snapshot_path(self.path)
            signature = path.stat()
            return _load_dictionary(str(path), signature.st_mtime_ns, signature.st_size)
        except OSError:
            return None

    def details(self) -> dict:
        payload = self._payload()
        if payload is None:
            return {"connected": False, "definition_language": "ko"}
        return {"connected": True, "definition_language": "ko", "headwords": len(payload["entries"]),
                **{key: payload.get(key) for key in ("source", "source_url", "license", "license_url", "coverage", "source_version", "imported_at")}}

    def lookup(self, word: str) -> dict:
        payload = self._payload()
        if payload is None:
            return {"word": word, "candidates": [], "status": "unconnected"}
        def candidates_for(keys, kind):
            candidates, seen = [], set()
            for key in keys:
                rows = payload["entries"].get(key, [])
                if not isinstance(rows, list):
                    continue
                for row in rows:
                    if not isinstance(row, dict) or row.get("language") != "ko":
                        continue
                    definition, identifier = row.get("definition"), row.get("id")
                    if not isinstance(definition, str) or not 0 < len(definition) <= 500 or not isinstance(identifier, str) or not identifier:
                        continue
                    if identifier in seen:
                        continue
                    seen.add(identifier)
                    candidates.append({"id": identifier, "definition": definition, "language": "ko",
                                       "source": row.get("source") or payload["source"],
                                       "source_url": row.get("source_url") or payload["source_url"],
                                       "license": row.get("license") or payload["license"],
                                       "license_url": row.get("license_url") or payload.get("license_url", ""),
                                       "lemma": row.get("headword") or key, "pos": row.get("pos", ""), "lookup_type": kind})
            return candidates

        key = normalize(word)
        candidates = candidates_for([key], "exact")
        if not candidates:
            candidates = candidates_for([lemma for lemma in _lemmas(key, self.language) if lemma != key], "inflected")
        total = len(candidates)
        return {"word": word, "candidates": candidates[:20], "status": "available" if candidates else "not_found",
                "total_candidates": total, "notice": f"뜻 후보 {total}개 중 앞의 20개를 표시합니다. 나머지는 사전 원문에서 확인하거나 직접 입력할 수 있습니다." if total > 20 else None}


def meanings(language: str, words: list[str], mode: str, explanation_language: str = "ko") -> dict:
    output = []
    for word in words:
        if mode == "real":
            output.append(LocalDictionaryProvider(language).lookup(word))
            continue
        key = demo_word_key(language, word)
        candidates = [{
            "id": identifier,
            "definition": ENGLISH_DEMO_MEANINGS[identifier] if explanation_language == "en" else definition,
            "language": explanation_language,
            "source": "DramaLogue 직접 작성한 데모 뜻 후보",
            "source_url": "/api/demo/rights",
        } for identifier, definition, _ in SENSES[language].get(key, [])]
        output.append({"word": word, "candidates": candidates, "status": "available" if candidates else "not_found"})
    return {"items": output}
