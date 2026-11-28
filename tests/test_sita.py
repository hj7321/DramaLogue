from hashlib import sha256
from types import SimpleNamespace

import httpx
import pytest

from backend import catalog
from backend.adapters import sita
from backend.adapters.providers import ProviderUnavailable
from backend.domain.search import search
from backend.domain.recommendations import recommend
from backend.models import RecommendationRequest, SearchRequest


@pytest.fixture
def reviewed(monkeypatch):
    # Synthetic fixture; exercise the actual parser without redistributing the film.
    cue = sita.Cue("01:00:00:01", sha256(b"They hire a guide.").hexdigest(), "hire",
                   ("고용하다", "(특히 美) (사람을) 고용하다"), "가이드를 고용해요.", "가이드를 구하는 이야기입니다.")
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


def test_distributed_deployment_needs_shared_rate_gate(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    for key in ("SITA_RATE_REDIS_URL", "SITA_RATE_REDIS_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    assert not sita.configured()
    with pytest.raises(ProviderUnavailable):
        sita._reserve_slot()


def test_shared_gate_requires_atomic_grant_and_sends_no_query_data(monkeypatch):
    monkeypatch.setenv("SITA_RATE_REDIS_URL", "https://rate.example.test")
    monkeypatch.setenv("SITA_RATE_REDIS_TOKEN", "test-only")
    grants = iter(["OK", None])

    def post(url, *, json, headers, timeout, follow_redirects):
        assert json == ["SET", "dramalogue:sita:request", "1", "NX", "EX", 11]
        assert not follow_redirects and headers["Authorization"] == "Bearer test-only"
        return httpx.Response(200, json={"result": next(grants)}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    assert sita.configured() and sita._reserve_slot()
    assert not sita._reserve_slot()


def test_local_gate_survives_separate_connections(monkeypatch, tmp_path):
    for key in ("VERCEL", "SITA_RATE_REDIS_URL", "SITA_RATE_REDIS_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(sita, "__file__", str(tmp_path / "backend" / "adapters" / "sita.py"))
    clock = iter([100.0, 109.0, 111.0])
    monkeypatch.setattr(sita.time, "time", lambda: next(clock))
    assert sita._reserve_slot()
    assert not sita._reserve_slot()
    assert sita._reserve_slot()
