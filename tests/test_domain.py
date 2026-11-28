"""Behavior tests for the approved local MVP. Never call live paid providers."""

import asyncio
import json
from datetime import datetime, timezone

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.adapters.dictionaries import LocalDictionaryProvider, demo_sense_id, meanings
from backend.adapters.providers import (
    DiscoveryQuery,
    OpenAIWebSearchProvider,
    ProviderSettings,
    ProviderUnavailable,
    verify_passage,
)
from backend.domain.analyzers import match_word
from backend.domain.demo import DEMO_RIGHTS, SENSES, get_demo_works
from backend.domain.rights import approved_url, permitted, ro_particle, supplement_notice
from backend.domain.search import InvalidSelection, search
from backend.main import app
from backend.models import Rights, SearchRequest


@pytest.mark.parametrize("language", ["en", "ja", "ko"])
def test_english_demo_definitions_resolve_to_their_original_senses(language):
    for word, senses in SENSES[language].items():
        candidates = meanings(language, [word], "demo", "en")["items"][0]["candidates"]
        assert [item["id"] for item in candidates] == [sense[0] for sense in senses]
        for item in candidates:
            assert item["language"] == "en"
            assert demo_sense_id(language, word, item["definition"]) == item["id"]


def test_real_dictionary_refuses_unsupported_definition_language():
    response = TestClient(app).post("/api/meanings", json={
        "mode": "real", "language": "en", "explanation_language": "en", "words": ["light"],
    })
    assert response.status_code == 422


def request(language="en", word="light", meaning="빛", work_ids=None, mode="demo"):
    return SearchRequest(mode=mode, language=language, work_ids=work_ids or [f"demo-{language}-1"], term={"id": "term-1", "word": word, "meaning": meaning, "confirmed": True})


def demo_work(identifier, mode):
    return next((work for work in get_demo_works() if work["id"] == identifier), None)


@pytest.mark.parametrize("language,word,meaning", [("en", "light", "빛"), ("ja", "光", "빛"), ("ko", "빛", "밝음")])
def test_five_matches_are_all_shown_and_have_real_spans(language, word, meaning):
    result = search(request(language, word, meaning), get_work=demo_work)
    assert result.status == "complete"
    assert len(result.selected_examples) == 5
    assert result.supplement_examples == []
    for example in result.selected_examples:
        assert "".join(segment.text for segment in example.segments) == example.quote
        assert any(segment.match for segment in example.segments)
        assert example.verification == "demo"
        assert "timestamp" not in example.model_dump()


@pytest.mark.parametrize("language,word,meaning", [("en", "run", "달리다"), ("ja", "走る", "달리다"), ("ko", "달리다", "뛰어서 가다")])
def test_all_partial_count_matches_and_no_supplement(language, word, meaning):
    result = search(request(language, word, meaning), get_work=demo_work)
    assert len(result.selected_examples) == 2
    assert {example.match_type for example in result.selected_examples} == {"exact", "inflected"}
    assert result.supplement_examples == []


@pytest.mark.parametrize("language,word,meaning", [("en", "hope", "희망"), ("ja", "希望", "희망"), ("ko", "희망", "바라는 마음")])
def test_only_zero_selected_gets_three_fictional_supplements(language, word, meaning):
    result = search(request(language, word, meaning), get_work=demo_work)
    assert result.selected_examples == []
    assert len(result.supplement_examples) == 3
    assert result.supplement_notice.endswith("명언·격언으로 예문으로 보완합니다.")
    assert all(example.work_id is None and example.verification == "demo" for example in result.supplement_examples)


def test_selection_order_and_meaning_are_respected():
    first = search(request(work_ids=["demo-en-2", "demo-en-1"]), get_work=demo_work)
    assert [item.work_id for item in first.selected_examples[:2]] == ["demo-en-2"] * 2
    assert len(first.selected_examples) == 5
    weight = search(request(meaning="가벼운"), get_work=demo_work)
    assert len(weight.selected_examples) == 1
    assert "bag" in weight.selected_examples[0].quote
    operate = search(request(word="run", meaning="운영하다"), get_work=demo_work)
    assert len(operate.selected_examples) == 1
    assert "shop" in operate.selected_examples[0].quote
    unknown = search(request(meaning="세금"), get_work=demo_work)
    assert unknown.status == "no_results"
    assert not unknown.selected_examples and not unknown.supplement_examples


def test_blocked_real_sources_never_trigger_external_fallback():
    work = get_demo_works()[0] | {"id": "real-1", "is_demo": False, "status": "rights_blocked", "source_url": "https://example.org/work", "source_id": "licensed-metadata"}
    result = search(request(mode="real", word="hope", meaning="희망", work_ids=["real-1"]), get_work=lambda *_: work, sources=[{"id": "licensed-metadata", "rights": {"retain_url": True}}])
    assert result.status == "blocked"
    assert not result.selected_examples and not result.supplement_examples
    assert result.searched_work_ids == []
    assert result.links[0].retain_url


def test_no_implicit_rights_to_store_discovery_links():
    work = get_demo_works()[0] | {"id": "real-1", "is_demo": False, "source_url": "https://example.org/work"}
    result = search(request(mode="real", work_ids=["real-1"]), get_work=lambda *_: work)
    assert not result.links[0].retain_url


@pytest.mark.parametrize("confirmed", [False, "true", 1, None])
def test_confirmation_must_be_actual_true_boolean(confirmed):
    data = request().model_dump()
    data["term"]["confirmed"] = confirmed
    with pytest.raises(ValidationError):
        SearchRequest.model_validate(data)


def test_invalid_selection_and_empty_meaning_are_rejected():
    with pytest.raises(InvalidSelection):
        search(request(work_ids=["demo-ja-1"]), get_work=demo_work)
    with pytest.raises(InvalidSelection):
        search(request(work_ids=["missing"]), get_work=demo_work)
    with pytest.raises(ValidationError):
        request(meaning="   ")
    with pytest.raises(ValidationError):
        request(work_ids=["demo-en-1", "demo-en-1"])


@pytest.mark.parametrize("language,text,word,kind", [
    ("en", "LIGHT shines; the bag is light.", "light", "exact"),
    ("en", "She ran beside us.", "run", "inflected"),
    ("ja", "彼女は駅まで走った。", "走る", "inflected"),
    ("ja", "🙂窓の光が見える。", "光", "exact"),
    ("ko", "그는 학교까지 달렸다.", "달리다", "inflected"),
    ("ko", "🙂빛이 들어온다.", "빛", "exact"),
])
def test_language_specific_inflections_and_unicode(language, text, word, kind):
    match = match_word(text, word, language)
    assert match is not None
    assert match.match_type == kind
    segments = match.segments(text)
    assert "".join(segment["text"] for segment in segments) == text
    assert all(segment["text"] for segment in segments)


@pytest.mark.parametrize("language,text,word", [("en", "The flight has landed.", "light"), ("en", "He sprinted away.", "run"), ("ja", "駅へ歩いた。", "走る"), ("ko", "학교에 걸어갔다.", "달리다"), ("ko", "빛나는 별", "빛")])
def test_no_substring_or_synonym_substitution(language, text, word):
    assert match_word(text, word, language) is None


@pytest.mark.parametrize("label,particle", [("영화 명대사", "로"), ("격언", "으로"), ("노래 가사", "로"), ("말", "로"), ("영화 명대사·노래 가사·격언", "으로")])
def test_korean_instrumental_particle(label, particle):
    assert ro_particle(label) == particle
    assert "(으)로" not in supplement_notice([label])


def test_rights_expiry_and_separate_actions():
    policy = Rights(display_excerpt=True, persist_text=False, expires_at="2027-01-01T00:00:00Z")
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert permitted(policy, "display_excerpt", now=now)
    assert not permitted(policy, "persist_text", now=now)
    assert not permitted(policy, "display_excerpt", now=datetime(2028, 1, 1, tzinfo=timezone.utc))
    assert not permitted(Rights(display_excerpt=True, expires_at="invalid"), "display_excerpt")
    assert not permitted(Rights(display_excerpt=True, expires_at="2029-01-01"), "display_excerpt")
    assert not permitted({}, "display_excerpt")


@pytest.mark.parametrize("url", ["http://example.org/page", "https://example.org.evil.test", "https://user:pass@example.org/", "https://example.org:444/", "https://localhost/", "javascript:alert(1)"])
def test_source_url_security(url):
    assert not approved_url(url, {"example.org"})


def test_original_passage_validation_rejects_wrong_identity_and_quote():
    values = dict(source_text="Hello there. A small light is on.", quote="A small light is on.", source_work_id="work-1", expected_work_id="work-1", source_episode_id="ep-2", expected_episode_id="ep-2", source_language="en", expected_language="en", source_url="https://approved.example/script", allowed_domains={"approved.example"}, rights=Rights.model_validate(DEMO_RIGHTS))
    assert verify_passage(**values) is not None
    for change in ({"quote": "A huge light is on."}, {"source_work_id": "work-2"}, {"source_episode_id": "ep-1"}, {"source_language": "ja"}, {"rights": Rights()}, {"excerpt_limit": 5}):
        assert verify_passage(**(values | change)) is None


def test_dictionary_disconnection_is_honest_and_demo_senses_independent(tmp_path):
    assert LocalDictionaryProvider("en", tmp_path).lookup("light")["status"] == "unconnected"
    response = meanings("en", ["light", "run", "unlisted"], "demo")
    assert [item["word"] for item in response["items"]] == ["light", "run", "unlisted"]
    assert len(response["items"][0]["candidates"]) == 2
    assert response["items"][2]["status"] == "not_found"
    (tmp_path / "en.json").write_text(json.dumps({"entries": {"light": [{"id": "1", "definition": "unlicensed", "language": "en"}]}}))
    assert LocalDictionaryProvider("en", tmp_path).lookup("light")["status"] == "unconnected"


def test_paid_provider_disabled_without_any_network():
    called = []
    def transport(_):
        called.append(True)
        raise AssertionError("Must not call network")
    provider = OpenAIWebSearchProvider(transport=httpx.MockTransport(transport))
    with pytest.raises(ProviderUnavailable):
        asyncio.run(provider.discover(DiscoveryQuery("light", "빛", ("Fictional",), "en")))
    assert not called


def test_discovery_only_accepts_allowlisted_urls_and_honors_call_cap():
    def transport(request):
        payload = json.loads(request.content)
        assert payload["store"] is False
        return httpx.Response(200, json={"output": [{"type": "web_search_call", "action": {"sources": [{"url": "https://approved.example/a", "title": "A"}, {"url": "https://evil.example/a"}]}}]})
    provider = OpenAIWebSearchProvider(ProviderSettings(enabled=True, contract_approved=True, source_access_approved=True, allowed_domains={"approved.example"}, model="test-only", max_calls=1), api_key="mock-only-not-a-key", transport=httpx.MockTransport(transport))
    query = DiscoveryQuery("light", "빛", ("Fictional",), "en")
    results = asyncio.run(provider.discover(query))
    assert len(results) == 1 and results[0].url == "https://approved.example/a"
    assert not results[0].retain_url
    with pytest.raises(ProviderUnavailable):
        asyncio.run(provider.discover(query))


def test_api_contract_validation_and_demo_provenance():
    client = TestClient(app)
    assert client.get("/api/health").json()["status"] == "ok"
    response = client.post("/api/search", json=request().model_dump())
    assert response.status_code == 200
    assert len(response.json()["selected_examples"]) == 5
    payload = request().model_dump()
    payload["term"]["confirmed"] = False
    assert client.post("/api/search", json=payload).status_code == 422
    assert client.get("/api/catalog?limit=999").status_code == 422
    assert client.get("/api/demo/rights").json()["notice"] == "데모 데이터—실제 드라마 대사 아님"
    assert client.get("/api/nonexistent").status_code == 404


def test_catalog_text_language_filter_and_pagination_are_exposed():
    client = TestClient(app)
    page = client.get("/api/catalog", params={"mode": "demo", "language": "ja", "text_language": "ja", "limit": 1}).json()
    assert len(page["items"]) == 1
    assert page["next_cursor"]
    following = client.get("/api/catalog", params={"mode": "demo", "language": "ja", "text_language": "ja", "limit": 1, "cursor": page["next_cursor"]}).json()
    assert following["items"][0]["id"] != page["items"][0]["id"]
    wrong_language = client.get("/api/catalog", params={"mode": "demo", "language": "ja", "text_language": "ko"}).json()
    assert wrong_language["items"] == []


def test_api_batch_limits_and_mixed_modes_are_rejected():
    client = TestClient(app)
    assert client.post("/api/meanings", json={"mode": "demo", "language": "en", "words": ["light"] * 11}).status_code == 422
    assert client.post("/api/search", json=request(mode="real").model_dump()).status_code == 422
    assert client.post("/api/search", json=request(work_ids=["demo-ja-1"]).model_dump()).status_code == 422
    payload = request().model_dump()
    payload["term"]["meaning"] = " "
    assert client.post("/api/search", json=payload).status_code == 422


def test_dictionary_connection_requires_readable_license_metadata(tmp_path):
    file = tmp_path / "ja.json"
    provider = LocalDictionaryProvider("ja", tmp_path)
    file.write_text('{broken', encoding="utf-8")
    assert provider.status().startswith("미연결")
    file.write_text(json.dumps({"entries": {}}), encoding="utf-8")
    assert provider.status().startswith("미연결")
    file.write_text(json.dumps({"license": "CC BY-SA 4.0", "source": "Test licensed dictionary", "source_url": "https://example.org/terms", "entries": {"光": [{"id": "light-1", "definition": "light", "language": "en"}]}}), encoding="utf-8")
    assert provider.status().startswith("연결됨")
    found = provider.lookup("光")
    assert found["status"] == "not_found"
    assert found["candidates"] == []  # Never relabel an English definition as Korean.


@pytest.mark.parametrize("host", ["10.0.0.1", "169.254.169.254", "192.168.1.1", "::1", "localhost", "sub.localhost", "internal.local"])
def test_even_allowlisted_local_network_targets_are_rejected(host):
    authority = f"[{host}]" if ":" in host else host
    assert not approved_url(f"https://{authority}/", {host})


@pytest.mark.parametrize("code", [403, 429, 500])
def test_provider_errors_do_not_become_empty_success(code):
    provider = OpenAIWebSearchProvider(
        ProviderSettings(enabled=True, contract_approved=True, source_access_approved=True, allowed_domains={"approved.example"}, model="mock", max_calls=1),
        api_key="test-fixture-only",
        transport=httpx.MockTransport(lambda _: httpx.Response(code, text="Do not expose source response")),
    )
    with pytest.raises(ProviderUnavailable) as exc:
        asyncio.run(provider.discover(DiscoveryQuery("light", "빛", ("Fictional",), "en")))
    assert "Do not expose" not in str(exc.value)


def test_missing_cjk_analyzer_is_error_not_zero_results(monkeypatch):
    monkeypatch.setattr("backend.domain.search.analyzer_status", lambda _: "unavailable")
    result = search(request("ko", "희망", "바라는 마음"), get_work=demo_work)
    assert result.status == "error"
    assert not result.selected_examples and not result.supplement_examples
    assert not result.searched_work_ids
