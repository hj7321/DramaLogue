"""Recommendations require actual selected-source evidence and editorial review."""

from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.adapters.dictionaries import meanings
from backend.domain import recommendations
from backend.domain.analyzers import match_word
from backend.domain.demo import get_demo_lines, get_demo_works
from backend.domain.recommendations import recommend
from backend.domain.search import InvalidSelection, search
from backend.main import app
from backend.models import RecommendationRequest, SearchRequest


def get_work(identifier, mode):
    return next((work for work in get_demo_works() if work["id"] == identifier), None)


def query(language="en", difficulty="low", kind="all", work_ids=None, mode="demo"):
    return RecommendationRequest(mode=mode, language=language, difficulty=difficulty,
                                 kind=kind, work_ids=work_ids or [f"demo-{language}-1"])


@pytest.mark.parametrize("language", ["en", "ja", "ko"])
@pytest.mark.parametrize("difficulty", ["low", "medium", "high"])
def test_every_level_has_words_and_idioms_with_verifiable_selected_work_evidence(language, difficulty):
    source = {line["id"]: line for line in get_demo_lines()}
    for index in (1, 2, 3):
        work_id = f"demo-{language}-{index}"
        result = recommend(query(language, difficulty, work_ids=[work_id]), get_work=get_work)
        assert result.status == "ready" and result.is_demo
        assert {item.kind for item in result.items} == {"word", "idiom"}
        assert result.coverage.returned_count == result.coverage.eligible_count == len(result.items)
        assert result.coverage.work_ids == [work_id]
        for item in result.items:
            assert item.difficulty == difficulty
            assert item.everyday_reason and item.difficulty_reason
            assert item.evidence
            for evidence in item.evidence:
                line = source[evidence.example_id]
                assert evidence.work_id == line["work_id"] == work_id
                assert line["sense_id"] == item.id
                assert match_word(line["quote"], item.word, language)


@pytest.mark.parametrize("language", ["en", "ja", "ko"])
def test_every_recommendation_continues_through_meaning_confirmation_and_search(language):
    for difficulty in ("low", "medium", "high"):
        result = recommend(query(language, difficulty), get_work=get_work)
        for item in result.items:
            definitions = meanings(language, [item.word], "demo")["items"][0]["candidates"]
            assert any(candidate["definition"] == item.meaning for candidate in definitions)
            response = search(SearchRequest(mode="demo", language=language,
                              work_ids=[f"demo-{language}-1"], term={"id": "chosen", "word": item.word,
                              "meaning": item.meaning, "confirmed": True}), get_work=get_work)
            assert response.status == "complete"
            assert response.selected_examples and not response.supplement_examples
            assert all(example.work_id == f"demo-{language}-1" for example in response.selected_examples)


def test_kind_filter_deduplication_and_selection_order():
    result = recommend(query(kind="idiom", work_ids=["demo-en-3", "demo-en-1"]), get_work=get_work)
    assert len(result.items) == 1
    assert result.items[0].kind == "idiom"
    assert [evidence.work_id for evidence in result.items[0].evidence] == ["demo-en-3", "demo-en-1"]
    assert result.coverage.work_ids == ["demo-en-3", "demo-en-1"]
    words = recommend(query(kind="word"), get_work=get_work)
    assert all(item.kind == "word" for item in words.items)


def test_unverified_text_and_specialist_words_are_not_recommended(monkeypatch):
    original = get_demo_lines()
    fixture = next(line for line in original if line["target_word"] == "friend")
    invalid_text = fixture | {"quote": "Nobody is waiting here."}
    specialist = fixture | {"id": "medical", "target_word": "angioplasty", "sense_id": "medical", "quote": "Angioplasty is scheduled."}
    monkeypatch.setattr(recommendations, "get_demo_lines", lambda: [invalid_text, specialist])
    response = recommend(query(), get_work=get_work)
    assert response.status == "empty" and response.items == []


def test_real_work_is_blocked_without_reading_demo_sources(monkeypatch):
    work = get_demo_works()[0] | {"id": "real-work", "is_demo": False}
    monkeypatch.setattr(recommendations, "get_demo_lines", lambda: pytest.fail("Cannot use demo evidence for real works"))
    response = recommend(query(mode="real", work_ids=["real-work"]), get_work=lambda *_: work)
    assert response.status == "blocked"
    assert not response.items and not response.is_demo
    assert response.coverage.work_ids == []


def test_permission_is_checked_before_displaying_recommendations():
    work = deepcopy(get_demo_works()[0])
    work["assets"][0]["rights"]["display_excerpt"] = False
    response = recommend(query(), get_work=lambda *_: work)
    assert response.status == "blocked" and response.items == []
    assert response.issues and response.coverage.work_ids == []


@pytest.mark.parametrize("overrides", [
    {"work_ids": []}, {"work_ids": ["a", "a"]}, {"work_ids": ["x"] * 21},
    {"difficulty": "expert"}, {"kind": "medical"}, {"language": "fr"},
])
def test_request_limits_and_enums(overrides):
    with pytest.raises(ValidationError):
        RecommendationRequest.model_validate(query().model_dump() | overrides)


def test_unknown_language_mismatched_and_wrong_mode_works_are_rejected():
    for request in [query(work_ids=["missing"]), query(language="ja", work_ids=["demo-en-1"]), query(mode="real")]:
        with pytest.raises(InvalidSelection):
            recommend(request, get_work=get_work)


def test_api_contract_and_validation():
    with TestClient(app) as client:
        response = client.post("/api/recommendations", json=query().model_dump())
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "ready" and payload["items"]
        assert "frequency" in payload["items"][0]
        assert client.post("/api/recommendations", json=query(work_ids=["missing"]).model_dump()).status_code == 422
        assert client.post("/api/recommendations", json=query().model_dump() | {"difficulty": "expert"}).status_code == 422


@pytest.mark.parametrize("language,word", [("ja", "気をつける"), ("ko", "잘 지내다")])
def test_concurrent_recommendation_and_dictionary_requests(language, word):
    # Rapid filter changes and separate tabs may overlap even if fetch is aborted.
    from backend.domain.analyzers import _japanese, _korean

    loader = _japanese if language == "ja" else _korean
    loader.__wrapped__.cache_clear()
    barrier = Barrier(4)

    def lookup(index):
        barrier.wait()
        for _ in range(6):
            if index % 2:
                assert meanings(language, [word], "demo")["items"][0]["candidates"]
            else:
                result = recommend(query(language), get_work=get_work)
                assert len(result.items) == 2

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lookup, range(4)))
