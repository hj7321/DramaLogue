import gzip
import json

import pytest
from fastapi.testclient import TestClient

from backend.adapters.dictionaries import LocalDictionaryProvider, _load_dictionary, _lemmas
from backend.main import app
from scripts.import_dictionaries import LICENSE_URL, extract_entry, import_file


def record(word="light", language="en", gloss="빛."):
    return {"word": word, "lang_code": language, "pos": "noun",
            "senses": [{"glosses": [gloss], "examples": [{"text": "DO NOT IMPORT QUOTES"}]}]}


def test_import_filters_attributed_korean_glosses_without_example_text(tmp_path):
    raw = tmp_path / "source.gz"
    entries = [record(), record(), record("光", "ja"), record("빛", "ko"),
               record("Licht", "de"), record("english-only", gloss="brightness"),
               record("lights", gloss="light의 복수형."),
               {**record("ran"), "senses": [{"glosses": ["달리다."], "form_of": [{"word": "run"}]}]}]
    with gzip.open(raw, "wt", encoding="utf-8") as handle:
        handle.write("\n".join(json.dumps(entry, ensure_ascii=False) for entry in entries))
    summary = import_file(raw, tmp_path / "out", source_version="test fixture")
    assert summary["en"]["headwords"] == summary["en"]["senses"] == 1
    for language in ("en", "ja", "ko"):
        text = (tmp_path / "out" / f"{language}.json").read_text(encoding="utf-8")
        assert "DO NOT IMPORT QUOTES" not in text
        payload = json.loads(text)
        assert payload["source_version"] == "test fixture"
        assert payload["license_url"] == LICENSE_URL
        assert len(payload["source_file_sha256"]) == 64
        candidate = next(iter(payload["entries"].values()))[0]
        assert candidate["source_url"].startswith("https://ko.wiktionary.org/wiki/")
        assert candidate["language"] == "ko"


def test_import_excludes_missing_empty_oversize_and_no_gloss():
    for entry in [record(gloss=""), record(gloss="가" * 501),
                  {**record(), "senses": [{"glosses": ["빛"], "tags": ["no-gloss"]}]}]:
        assert extract_entry(entry)[2] == []
    assert extract_entry(record("x" * 81)) is None


def test_local_dictionary_cache_refresh_and_candidate_limit(tmp_path):
    path = tmp_path / "en.json"
    payload = {"source": "Test", "source_url": "https://example.org", "license": "CC BY-SA 4.0",
               "license_url": LICENSE_URL, "entries": {"light": [
                   {"id": str(i), "definition": f"뜻 {i}", "language": "ko"} for i in range(23)]}}
    path.write_text(json.dumps(payload), encoding="utf-8")
    _load_dictionary.cache_clear()
    provider = LocalDictionaryProvider("en", tmp_path)
    first = provider.lookup("LIGHT")
    assert len(first["candidates"]) == 20
    assert first["total_candidates"] == 23 and "23개" in first["notice"]
    provider.lookup("light")
    assert _load_dictionary.cache_info().hits >= 1
    payload["entries"]["light"] = [{"id": "new", "definition": "새 풀이", "language": "ko"}]
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert provider.lookup("light")["candidates"][0]["definition"] == "새 풀이"


@pytest.mark.parametrize("language,word,lemma", [("en", "ran", "run"), ("ja", "走った", "走る"),
                                               ("ko", "학교에서", "학교"), ("ko", "달렸다", "달리다")])
def test_actual_analyzers_expand_inflections_only(language, word, lemma):
    assert lemma in _lemmas(word, language)
    assert _lemmas(word + " extra", language) == []


@pytest.mark.parametrize("language,word,definition", [("en", "complicated", "복잡"), ("ja", "光", "빛"), ("ko", "빛", "빛")])
def test_imported_dictionary_real_api_returns_korean_with_attribution(language, word, definition):
    response = TestClient(app).post("/api/meanings", json={"mode": "real", "language": language, "words": [word]})
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["status"] == "available"
    assert any(definition in candidate["definition"] for candidate in item["candidates"])
    assert all(candidate["language"] == "ko" and candidate["license_url"] == LICENSE_URL for candidate in item["candidates"])


def test_unknown_word_does_not_fabricate_meaning_and_sources_report_actual_connection():
    client = TestClient(app)
    item = client.post("/api/meanings", json={"language": "en", "words": ["zzzzunlistedzzzz"]}).json()["items"][0]
    assert item["status"] == "not_found" and item["candidates"] == []
    details = client.get("/api/sources").json()["providers"]["dictionary_details"]
    assert all(details[lang]["connected"] and details[lang]["headwords"] > 1000 for lang in ("en", "ja", "ko"))


def test_search_keeps_dictionary_credit_and_detects_user_edits():
    response = TestClient(app).post("/api/search", json={"mode": "demo", "language": "en", "work_ids": ["demo-en-1"],
        "term": {"id": "term", "word": "light", "meaning": "빛", "confirmed": True,
                 "meaning_source": {"source": "Test dictionary", "source_url": "https://example.org/light",
                     "license": "CC BY-SA 4.0", "license_url": LICENSE_URL, "original_definition": "빛.", "modified": False}}})
    assert response.status_code == 200
    assert response.json()["meaning_source"]["modified"] is True
    assert response.json()["meaning_source"]["original_definition"] == "빛."
