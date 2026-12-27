from dataclasses import replace
from hashlib import sha256
import os
from types import SimpleNamespace

import httpx
import pytest

from backend import catalog
from backend.adapters import sita
from backend.adapters.reviewed import match_expression
from backend.adapters.providers import ProviderUnavailable
from backend.adapters.sita_review import Cue
from backend.domain.search import search
from backend.domain.recommendations import recommend
from backend.models import RecommendationRequest, SearchRequest


@pytest.fixture
def reviewed(monkeypatch):
    # Synthetic fixture; exercise the actual parser without redistributing the film.
    cue = Cue("01:00:00:01", sha256(b"They hire a guide.").hexdigest(),
              "가이드를 고용해요.", "가이드를 구하는 이야기입니다.")
    hire = next(item for item in sita.EXPRESSIONS if item.word == "hire")
    monkeypatch.setattr(sita, "EXPRESSIONS", (replace(hire, frames=(cue.frame,)),))
    monkeypatch.setattr(sita, "CUES", (cue,))
    text = ('### Transcript for "Sita Sings the Blues" (see sitasingstheblues.com).\n'
            '### Creative Commons Attribution-ShareAlike 3.0 (CC-BY-SA) license;\n'
            '### see http://creativecommons.org/licenses/by-sa/3.0/ for details.\n'
            '01:00:00:00\tAn unreviewed lyric with hire.\n01:00:00:01\tThey hire a guide.\n')
    calls = []

    def fetch(url, limit):
        calls.append(url)
        return "User-agent: *\nCrawl-delay: 10\n" if url.endswith("robots.txt") else text

    monkeypatch.setattr(sita, "transcript", sita.OfficialTranscript())
    monkeypatch.setattr(sita, "_fetch_prefix", fetch)
    return text, calls


def lookup(meaning, works=(sita.WORK_ID,), word="hire"):
    req = SearchRequest(mode="real", language="en", work_ids=list(works),
                        term={"id": "t", "word": word, "meaning": meaning, "confirmed": True})
    return search(req, get_work=catalog.get_work, sources=catalog.sources_payload()["sources"])


def test_sita_catalog_and_source_verified_meaning_search(reviewed):
    work, = catalog.list_catalog("real", q="Sita Sings the Blues", country="US", text_language="en",
                                 status="original_verified")["items"]
    assert work["assets"][0]["kind"] == "transcript"
    result = lookup("(특히 美) (사람을) 고용하다.")
    assert result.status == "complete" and result.searched_work_ids == [sita.WORK_ID]
    example, = result.selected_examples
    assert example.verification == "source_verified" and "timestamp" not in example.model_dump()
    assert example.context == "가이드를 구하는 이야기입니다."
    assert example.quote == "They hire a guide." and example.rights.evidence_url == sita.LICENSE
    assert [s.text for s in example.segments if s.match] == ["hire"]
    assert lookup("빌리다, 임대하다.").status == "no_results"
    mixed = lookup("고용하다", ("wd:Q193462", sita.WORK_ID))
    assert mixed.status == "partial" and len(mixed.selected_examples) == 1 and not mixed.supplement_examples
    assert reviewed[1] == [sita.ORIGIN + "/robots.txt", sita.URL]


@pytest.mark.parametrize("before,after", [
    ("They hire a guide.", "Someone changed the line."), ("CC-BY-SA", "NC"),
    ("01:00:00:01", "01:00:00:07"), ("Sita Sings the Blues", "Unknown edition"),
])
def test_changed_text_license_or_identity_blocks_excerpts(reviewed, before, after):
    with pytest.raises(ProviderUnavailable):
        sita.verify_cues(reviewed[0].replace(before, after))


def test_recommendations_use_selected_assets_and_checked_senses(reviewed):
    request = RecommendationRequest(mode="real", language="en", work_ids=[sita.WORK_ID, "wd:Q193462"],
                                    difficulty="medium")
    response = recommend(request, get_work=catalog.get_work)
    item, = response.items
    assert response.status == "ready" and response.coverage.work_ids == [sita.WORK_ID]
    assert item.word == "hire" and item.evidence[0].source_url == sita.URL
    assert item.dictionary_candidate_id and lookup(item.meaning).selected_examples[0].id == item.evidence[0].example_id
    assert recommend(request.model_copy(update={"kind": "idiom"}), get_work=catalog.get_work).status == "empty"


def test_search_cache_never_outlives_transcript_or_caches_partial_results(reviewed, monkeypatch):
    from fastapi.testclient import TestClient
    from backend.main import app

    now = 10_000
    monkeypatch.setattr(sita, "time", SimpleNamespace(monotonic=lambda: now))
    client = TestClient(app)
    data = {"mode": "real", "language": "en", "work_ids": [sita.WORK_ID],
            "term": {"id": "t", "word": "hire", "meaning": "고용하다", "confirmed": True}}
    first = client.post("/api/search", json=data)
    first.raise_for_status()
    assert first.headers["cache-control"] == "private, max-age=3600"
    now += 3599
    for meaning in ("고용하다", "빌리다"):
        data["term"]["meaning"] = meaning
        response = client.post("/api/search", json=data)
        assert response.headers["cache-control"] == "private, max-age=1"
    assert reviewed[1] == [sita.ORIGIN + "/robots.txt", sita.URL]
    now += 1
    assert client.post("/api/search", json=data).headers["cache-control"] == "private, max-age=3600"
    assert reviewed[1] == [sita.ORIGIN + "/robots.txt", sita.URL] * 2
    data["work_ids"].append("wd:Q193462")
    assert client.post("/api/search", json=data).headers["cache-control"] == "no-store"


@pytest.mark.parametrize("problem", ["deny", "timeout"])
def test_source_problem_is_not_zero_results_or_fallback(reviewed, monkeypatch, problem):
    def failed(url, limit):
        assert url.endswith("robots.txt")
        if problem == "deny":
            return "User-agent: *\nDisallow: /"
        raise httpx.ReadTimeout("timeout")
    monkeypatch.setattr(sita, "_fetch_prefix", failed)
    result = lookup("고용하다")
    assert result.status == "error" and not result.selected_examples and not result.supplement_examples
    assert result.links[0].url == sita.URL and not result.searched_work_ids


@pytest.fixture
def vercel_store(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    for prefix in ("SITA_RATE_REDIS", "KV_REST_API", "UPSTASH_REDIS_REST"):
        for suffix in ("URL", "TOKEN"):
            monkeypatch.delenv(f"{prefix}_{suffix}", raising=False)


def test_distributed_deployment_needs_shared_rate_gate(vercel_store):
    assert not sita.configured()
    with pytest.raises(ProviderUnavailable):
        sita._reserve_slot()


@pytest.mark.parametrize("prefix", ["SITA_RATE_REDIS", "KV_REST_API", "UPSTASH_REDIS_REST"])
def test_shared_gate_requires_atomic_grant_and_sends_no_query_data(monkeypatch, vercel_store, prefix):
    monkeypatch.setenv(f"{prefix}_URL", "https://rate.example.test")
    monkeypatch.setenv(f"{prefix}_TOKEN", "test-only")
    grants = iter(["OK", None])

    def post(url, *, json, headers, timeout, follow_redirects):
        assert url == "https://rate.example.test"
        assert json == ["SET", "dramalogue:sita:request", "1", "NX", "EX", 11]
        assert not follow_redirects and headers["Authorization"] == "Bearer test-only"
        return httpx.Response(200, json={"result": next(grants)}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    assert sita.configured() and sita._reserve_slot()
    assert not sita._reserve_slot()


@pytest.mark.parametrize("url,token", [
    ("https://rate.example.test", ""), ("", "token"), ("http://rate.example.test", "token"),
    ("https://", "token"), ("https://[", "token"), ("https://user@rate.example.test", "token"),
])
def test_partial_or_invalid_override_never_uses_marketplace_credentials(monkeypatch, vercel_store, url, token):
    monkeypatch.setenv("KV_REST_API_URL", "https://kv.example.test")
    monkeypatch.setenv("KV_REST_API_TOKEN", "marketplace-only")
    monkeypatch.setenv("SITA_RATE_REDIS_URL", url)
    monkeypatch.setenv("SITA_RATE_REDIS_TOKEN", token)
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: pytest.fail("invalid credentials"))
    assert not sita.configured()
    with pytest.raises(ProviderUnavailable):
        sita._reserve_slot()


def test_vercel_uses_custom_pair_first_and_ignores_read_only_token(monkeypatch, vercel_store):
    monkeypatch.setenv("KV_REST_API_URL", "https://kv.example.test")
    monkeypatch.setenv("KV_REST_API_READ_ONLY_TOKEN", "read-only")
    assert not sita.configured()
    monkeypatch.setenv("KV_REST_API_TOKEN", "marketplace-only")
    monkeypatch.setenv("SITA_RATE_REDIS_URL", "https://rate.example.test")
    monkeypatch.setenv("SITA_RATE_REDIS_TOKEN", "test-only")
    assert sita._rate_store() == ("https://rate.example.test", "test-only")


def test_local_gate_survives_separate_connections(monkeypatch, tmp_path):
    for key in ("VERCEL", "SITA_RATE_REDIS_URL", "SITA_RATE_REDIS_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("KV_REST_API_URL", "https://kv.example.test")
    monkeypatch.setenv("KV_REST_API_TOKEN", "marketplace-only")
    monkeypatch.setattr(sita, "__file__", str(tmp_path / "backend" / "adapters" / "sita.py"))
    clock = iter([100.0, 109.0, 111.0])
    monkeypatch.setattr(sita.time, "time", lambda: next(clock))
    assert sita._reserve_slot()
    assert not sita._reserve_slot()
    assert sita._reserve_slot()


def test_reviewed_inventory_and_dictionary_ids():
    from backend.adapters.dictionaries import LocalDictionaryProvider
    from backend.domain.recommendations import MAX_RECOMMENDATIONS

    assert sita.source().scope_counts() == {"lines": 52, "words": 56, "idioms": 11}
    assert len({cue.frame for cue in sita.CUES}) == len(sita.CUES)
    assert len({item.word for item in sita.EXPRESSIONS}) == len(sita.EXPRESSIONS)
    assert {frame for item in sita.EXPRESSIONS for frame in item.frames} == {cue.frame for cue in sita.CUES}
    for level in ("low", "medium", "high"):
        items = [item for item in sita.EXPRESSIONS if item.level == level]
        assert 0 < len(items) <= MAX_RECOMMENDATIONS
        assert {item.kind for item in items} == {"word", "idiom"}
    for item in sita.EXPRESSIONS:
        assert 1 <= len(set(item.frames)) == len(item.frames) <= 5
        assert item.everyday and item.difficulty
        candidates = LocalDictionaryProvider("en").lookup(item.word)["candidates"]
        assert set(item.dictionary_ids) <= {row["id"] for row in candidates}, item.word


def test_reviewed_meanings_are_work_specific_and_offline(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.main import app

    monkeypatch.setattr(sita.transcript, "read", lambda: pytest.fail("no transcript before confirmation"))
    client = TestClient(app)
    base = {"mode": "real", "language": "en", "words": ["by the way", "right away", "hire", "notaword"]}
    for ids in ([], ["wd:Q193462"]):
        rows = client.post("/api/meanings", json={**base, "work_ids": ids}).json()["items"]
        assert not any(c["lookup_type"] == "reviewed" for row in rows for c in row["candidates"])
    rows = client.post("/api/meanings", json={**base, "work_ids": [sita.WORK_ID]}).json()["items"]
    assert [c["lookup_type"] for c in rows[0]["candidates"]] == ["reviewed", "exact"]
    assert rows[0]["candidates"][0]["definition"] == "그런데"
    assert rows[1]["candidates"][0]["definition"] == "즉시"
    assert rows[1]["status"] == "available" and rows[1]["total_candidates"] == 1
    assert "고용하다" in rows[2]["candidates"][0]["definition"]
    assert not rows[3]["candidates"]
    work = catalog.get_work(sita.WORK_ID, "real")
    work["assets"][0]["rights"]["translate"] = False
    monkeypatch.setattr(catalog, "get_work", lambda identifier, mode: work)
    rows = client.post("/api/meanings", json={**base, "work_ids": [sita.WORK_ID]}).json()["items"]
    assert not rows[1]["candidates"]


def test_verified_phrase_inflections_and_isolated_senses(monkeypatch):
    item = next(item for item in sita.EXPRESSIONS if item.word == "take care of")
    monkeypatch.setattr(sita.transcript, "read", lambda: (
        {item.frames[0]: "We've taken care of our neighbor."}, "2026-12-26T12:00:00Z"
    ))
    for word, how in [("take care of", "inflected"), ("taken care of", "exact")]:
        result, = lookup("돌보다", word=word).selected_examples
        assert result.match_type == how
        assert [s.text for s in result.segments if s.match] == ["taken care of"]
    assert not lookup("처리하다", word="take care of").selected_examples
    assert not lookup("돌보다", word="care").selected_examples
    assert not lookup("그런데", word="way").selected_examples
    assert not lookup("빌리다", word="hire").selected_examples
    assert not lookup("놀다", word="play").selected_examples
    assert not match_expression(item, "They take extra care of it.", item.word)


@pytest.mark.skipif(os.getenv("SITA_LIVE_TEST") != "1", reason="opt-in official transcript check")
def test_live_all_sita_recommendations_match_their_reviewed_lines(monkeypatch):
    from backend.adapters.dictionaries import meanings

    # Share a single gated read across all checks, with no transcript written to disk.
    monkeypatch.setattr(sita, "transcript", sita.OfficialTranscript())
    lines, _ = sita.transcript.read()
    assert set(lines) == {cue.frame for cue in sita.CUES}
    for level in ("low", "medium", "high"):
        request = RecommendationRequest(language="en", work_ids=[sita.WORK_ID], difficulty=level)
        items = recommend(request, get_work=catalog.get_work).items
        expected = {item.word: item for item in sita.EXPRESSIONS if item.level == level}
        assert {item.word for item in items} == set(expected)
        for item in items:
            approved = {f"sita-en-{frame}" for frame in expected[item.word].frames}
            assert {proof.example_id for proof in item.evidence} == approved, item.word
            rows = meanings("en", [item.word], "real")["items"]
            sita.source().add_reviewed_meanings(rows)
            choice = rows[0]["candidates"][0]
            assert choice["id"] == item.dictionary_candidate_id
            for definition in (item.meaning, choice["definition"]):
                results = lookup(definition, word=item.word).selected_examples
                assert {ex.id for ex in results} == approved, item.word
                assert all(ex.context and ex.explanation and ex.source_url == sita.URL
                           and any(seg.match for seg in ex.segments) for ex in results)
