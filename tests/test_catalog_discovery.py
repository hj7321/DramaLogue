"""Bounded metadata discovery is tested with synthetic Wikidata API responses."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json

from fastapi.testclient import TestClient
import httpx
import pytest

from backend import catalog
from backend.adapters import wikidata
from backend.main import app


def claim(value):
    return {"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": value}}}


def entity(qid="Q101", title="Gossip Girl", language="Q1860", country="Q30", kind="Q5398426", year=2007):
    return {"id": qid, "labels": {"en": {"value": title}, "ko": {"value": "가십 걸"}},
            "aliases": {"ko": [{"value": "가십걸"}]}, "claims": {
                "P31": [claim({"id": kind})], "P364": [claim({"id": language})],
                "P495": [claim({"id": country})],
                "P580": [claim({"time": f"+{year}-09-19T00:00:00Z", "precision": 11})]}}


def mock_api(entities, *, language_errors=None, classes=None):
    calls = []

    def handle(request):
        calls.append(request)
        assert request.url.host == "www.wikidata.org"
        assert request.url.path == "/w/api.php"
        params = request.url.params
        if params["action"] == "wbsearchentities":
            error = (language_errors or {}).get(params["language"])
            if error:
                return httpx.Response(error)
            return httpx.Response(200, json={"search": [{"id": qid} for qid in entities]})
        assert params["action"] == "wbgetentities"
        all_entities = {**entities, **(classes or {})}
        return httpx.Response(200, json={"entities": {qid: all_entities[qid] for qid in params["ids"].split("|") if qid in all_entities}})

    return httpx.MockTransport(handle), calls


@pytest.fixture(autouse=True)
def isolated_state(monkeypatch):
    monkeypatch.setattr(wikidata, "_cooldown_until", 0)
    monkeypatch.setattr(wikidata, "_last_api_request", 0)
    monkeypatch.setattr(catalog, "_discovery_cache", {})


@pytest.fixture
def local_data(tmp_path, monkeypatch):
    path = tmp_path / "data"
    path.mkdir()
    for name, value in (("catalog.json", []), ("sources.json", []), ("coverage.json", [])):
        (path / name).write_text(json.dumps(value), encoding="utf-8")
    monkeypatch.setattr(catalog, "DATA", path)
    monkeypatch.setattr(catalog, "_signature", ())
    return path


def resolved_work(qid="Q101", year=2007):
    transport, _ = mock_api({qid: entity(qid, year=year)})
    return wikidata.resolve_works([qid], "en", transport=transport)["items"][0]


def test_discovery_checks_all_title_languages_and_keeps_remakes_separate():
    transport, calls = mock_api({"Q101": entity(), "Q102": entity("Q102", year=2021)})
    result = wikidata.discover_titles("가십걸", "en", transport=transport)
    assert result["status"] == "complete"
    assert {work["id"] for work in result["items"]} == {"wd:Q101", "wd:Q102"}
    assert {work["year"] for work in result["items"]} == {2007, 2021}
    assert all(work["media_type"] == "tv_series" and work["text_languages"] == [] for work in result["items"])
    assert all(work["provenance"]["year_property"] == "P580" for work in result["items"])
    assert {request.url.params["language"] for request in calls if request.url.params["action"] == "wbsearchentities"} == {"ko", "en", "ja"}
    assert len(calls) == 4


@pytest.mark.parametrize("language,country,original,kind,expected", [
    ("en", "Q145", "Q1860", "Q11424", "film"),
    ("ja", "Q17", "Q5287", "Q63952888", "anime_series"),
    ("ko", "Q884", "Q9176", "Q5398426", "tv_series"),
])
def test_country_language_and_media_scope(language, country, original, kind, expected):
    transport, _ = mock_api({"Q101": entity(language=original, country=country, kind=kind)})
    work = wikidata.resolve_works(["Q101"], language, transport=transport)["items"][0]
    assert work["original_language"] == language
    assert work["media_type"] == expected


def test_unrelated_unknown_and_multilingual_candidates_are_not_inferred():
    candidates = {"Q101": entity(country="Q16"), "Q102": entity("Q102", language="Q150"),
                  "Q103": entity("Q103", kind="Q999"), "Q104": entity("Q104"), "Q105": entity("Q105")}
    candidates["Q104"]["claims"]["P364"].append(claim({"id": "Q150"}))
    candidates["Q105"]["claims"].pop("P495")
    transport, _ = mock_api(candidates)
    result = wikidata.resolve_works(list(candidates), "en", transport=transport)
    assert result["status"] == "complete" and result["items"] == []
    assert "후보 5개" in result["issues"][0]


def test_type_parent_evidence_does_not_claim_live_action():
    parents = {"Q999": {"id": "Q999", "claims": {"P279": [claim({"id": "Q5398426"})]}}}
    transport, calls = mock_api({"Q101": entity(kind="Q999")}, classes=parents)
    work = wikidata.resolve_works(["Q101"], "en", transport=transport)["items"][0]
    assert work["media_type"] == "tv_series"
    assert "Q5398426" in work["provenance"]["wikidata_type_ancestors"]
    assert len(calls) == 2


def test_search_snippet_or_typo_does_not_replace_a_verified_title():
    transport, _ = mock_api({"Q101": entity()})
    result = wikidata.discover_titles("Gossipp Girl", "en", transport=transport)
    assert result["items"] == []


def test_upstream_errors_are_not_successful_empty_searches():
    transport, _ = mock_api({}, language_errors={"en": 500, "ko": 502, "ja": 500})
    result = wikidata.discover_titles("title", "en", transport=transport)
    assert result["status"] == "error" and len(result["issues"]) == 3


def test_partial_language_failure_preserves_verified_results():
    transport, _ = mock_api({"Q101": entity()}, language_errors={"ko": 500})
    result = wikidata.discover_titles("Gossip Girl", "en", transport=transport)
    assert result["status"] == "partial" and len(result["items"]) == 1


@pytest.mark.parametrize("status,payload", [(429, {}), (503, {}), (200, {"error": {"code": "maxlag"}})])
def test_rate_limit_stops_the_chain_and_honors_retry_after(status, payload):
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(status, headers={"Retry-After": "120"}, json=payload)

    transport = httpx.MockTransport(handle)
    result = wikidata.discover_titles("Gossip Girl", "en", transport=transport)
    assert result["status"] == "error" and len(calls) == 1
    assert wikidata.discover_titles("Other title", "ko", transport=transport)["status"] == "error"
    assert len(calls) == 1
    assert wikidata._cooldown_until > wikidata.time.monotonic() + 110


def test_entity_redirect_and_missing_identity_are_not_accepted():
    wrong = entity("Q102")
    transport, _ = mock_api({"Q101": wrong})
    result = wikidata.resolve_works(["Q101"], "en", transport=transport)
    assert result["items"] == [] and result["status"] == "partial"


def test_forbidden_access_stops_without_retrying_other_languages_or_routes():
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(403, text="Respect robot policy")

    result = wikidata.discover_titles("Gossip Girl", "en", transport=httpx.MockTransport(handle))
    assert result["status"] == "error" and len(calls) == 1
    assert "자동 접근을 제한" in result["issues"][0]


def test_discovered_metadata_survives_rebuild_and_keeps_independent_links(local_data):
    work = resolved_work()
    link = {"source_id": "reviewed-index", "title": "Index", "url": "https://example.org/index", "note": "No dialogue rights", "checked_at": "2026-11-24"}
    (local_data / "source-links.json").write_text(json.dumps({work["id"]: [link]}), encoding="utf-8")
    assert catalog.save_discovered_works([work]) == 1
    result = catalog.get_work(work["id"], "real")
    assert result["status"] == "text_listed" and result["source_links"] == [link]
    assert result["text_languages"] == [] and result["assets"] == [] and result["verified_episode_count"] is None
    (local_data / "catalog.json").write_text(json.dumps([resolved_work("Q102", 2021)]), encoding="utf-8")
    assert catalog.get_work(work["id"], "real")["source_links"] == [link]
    assert catalog.list_catalog("real", q="가십걸")["total"] == 2
    assert catalog.list_catalog("real", q="가십 걸")["total"] == 2
    assert catalog.save_discovered_works([work]) == 0
    assert catalog.list_catalog("real")["coverage"][-1]["status"] == "partial"


def test_legacy_series_bucket_is_honest_and_animation_is_preserved(local_data):
    work = resolved_work()
    work["media_type"] = "other"
    work["provenance"] = {"wikidata_instance_of": "Q999"}
    animated = deepcopy(work) | {"id": "wd:Q102", "media_type": "anime_series"}
    (local_data / "catalog.json").write_text(json.dumps([work, animated]), encoding="utf-8")
    (local_data / "import-progress.json").write_text(json.dumps({"us-series": {"seen_ids": [work["id"], animated["id"]]}}), encoding="utf-8")
    assert catalog.get_work(work["id"], "real")["media_type"] == "tv_series"
    assert catalog.get_work(animated["id"], "real")["media_type"] == "anime_series"


def test_image_registry_is_overlaid_without_storing_it_in_discoveries(local_data):
    work = resolved_work()
    image = {"role": "still", "role_evidence": "Film still from synthetic test", "role_evidence_url": "https://commons.wikimedia.org/wiki/File:Example.jpg", "url": "https://upload.wikimedia.org/image.jpg", "source_url": "https://commons.wikimedia.org/wiki/File:Example.jpg", "license_name": "CC0", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/", "attribution": "Test", "kind": "representative_image", "checked_at": "2026-11-24", "filename": "Example.jpg", "evidence_url": "https://commons.wikimedia.org/wiki/File:Example.jpg"}
    (local_data / "work-images.json").write_text(json.dumps({work["id"]: image}), encoding="utf-8")
    catalog.save_discovered_works([work | {"image": image}])
    assert catalog.get_work(work["id"], "real")["image"] == image
    assert "image" not in json.loads((local_data / "discovered-works.json").read_text(encoding="utf-8"))[0]


def test_concurrent_saves_do_not_drop_work_metadata(local_data):
    works = [resolved_work("Q101"), resolved_work("Q102", 2021)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda work: catalog.save_discovered_works([work]), works))
    assert catalog.list_catalog("real")["total"] == 2
    assert list(local_data.glob("*.tmp")) == []


def test_only_successful_discovery_is_cached(local_data, monkeypatch):
    calls = []
    work = resolved_work()

    def discover(q, language):
        calls.append((q, language))
        return {"items": [] if len(calls) == 1 else [work], "status": "error" if len(calls) == 1 else "complete", "issues": []}

    monkeypatch.setattr(wikidata, "discover_titles", discover)
    assert catalog.discover_catalog("Gossip Girl", "en")["status"] == "error"
    assert catalog.discover_catalog("Gossip Girl", "en")["added_count"] == 1
    assert catalog.discover_catalog("Gossip Girl", "en")["added_count"] == 0
    assert len(calls) == 2


def test_discovery_endpoint_validation_and_storage_failure(local_data, monkeypatch):
    monkeypatch.setattr(wikidata, "discover_titles", lambda *_: {"items": [resolved_work()], "status": "complete", "issues": []})
    client = TestClient(app)
    assert client.post("/api/catalog/discover", json={"q": " ", "language": "en"}).status_code == 422
    assert client.post("/api/catalog/discover", json={"q": "Gossip Girl", "language": "es"}).status_code == 422
    result = client.post("/api/catalog/discover", json={"q": "Gossip Girl", "language": "en"}).json()
    assert result["added_count"] == 1 and result["items"][0]["media_type"] == "tv_series"

    def fail_save(_):
        raise OSError("synthetic disk failure")

    monkeypatch.setattr(catalog, "save_discovered_works", fail_save)
    failure = client.post("/api/catalog/discover", json={"q": "Gossip Girl", "language": "en"}).json()
    assert failure["status"] == "error" and failure["items"] == []
    assert "저장하지 못했습니다" in failure["issues"][-1]
