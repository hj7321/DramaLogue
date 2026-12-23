"""A poster lookup uses an unambiguous Wikidata title identifier, never a title search."""
import json
from io import BytesIO
from urllib.parse import parse_qs, urlsplit

import pytest
from pydantic import ValidationError

from backend import catalog
from backend.models import Work
from scripts import import_catalog, import_poster_ids


def work(qid, *values):
    statements = [{"mainsnak": {"snaktype": "value", "datavalue": {"value": value}}}
                  for value in values]
    statements.append({"rank": "deprecated", "mainsnak": {
        "snaktype": "value", "datavalue": {"value": "tt1234567"}}})
    return import_catalog.normalise_entity({
        "id": qid, "labels": {"en": {"value": "Same title"}}, "claims": {"P345": statements},
    }, "us-film")


def test_only_one_current_title_identifier_is_accepted():
    assert work("Q1", "tt0000001", "tt0000001")["imdb_id"] == "tt0000001"
    assert work("Q1", "tt0000001", "tt0000002")["imdb_id"] is None
    assert work("Q1")["imdb_id"] is None


def test_snapshot_only_matches_exact_requested_entities_with_one_title_id(monkeypatch):
    prefix = "http://www.wikidata.org/entity/"
    pairs = [
        (prefix + "Q1", "tt0000001"), (prefix + "Q1", "tt0000001"),
        (prefix + "Q2", "tt0000002"), (prefix + "Q2", "tt0000003"),
        (prefix + "Q3", "nm0000003"), ("https://example.org/Q3", "tt0000003"),
        (prefix + "Q4", "tt0000004"),
    ]
    rows = [{"work": {"value": uri}, "imdb": {"value": imdb}} for uri, imdb in pairs]

    def response(request, timeout):
        return BytesIO(json.dumps({"results": {"bindings": rows}}).encode())

    monkeypatch.setattr(import_poster_ids, "urlopen", response)
    assert import_poster_ids.title_ids(["wd:Q1", "wd:Q2", "wd:Q3"]) == {"wd:Q1": "tt0000001"}
    with pytest.raises(ValueError):
        import_poster_ids.title_ids(["wd:Q1 }"])


@pytest.mark.parametrize("invalid", ["https://example.org/tt1234567", "nm1234567", "tt12", "tt1234567/.."])
def test_invalid_ids_cannot_be_passed_through_the_registry_or_work_model(invalid):
    title = work("Q1", invalid)
    assert title["imdb_id"] is None
    assert "imdb_id" not in catalog._overlay_work(title, {}, {}, {"wd:Q1": invalid})
    with pytest.raises(ValidationError):
        Work.model_validate({**title, "imdb_id": invalid})


def test_registry_is_keyed_by_real_work_id_and_refreshes_when_changed(tmp_path, monkeypatch):
    monkeypatch.setattr(catalog, "DATA", tmp_path)
    monkeypatch.setattr(catalog, "HOSTED", False)
    monkeypatch.setattr(catalog, "_signature", ())
    titles = [work("Q1"), work("Q2"), work("Q3")]
    (tmp_path / "catalog.json").write_text(json.dumps(titles), encoding="utf-8")
    registry = tmp_path / "work-imdb.json"
    registry.write_text('{"wd:Q1": "tt0000001"}', encoding="utf-8")
    assert catalog.get_work("wd:Q1", "real")["imdb_id"] == "tt0000001"
    assert "imdb_id" not in catalog.get_work("wd:Q3", "real")
    registry.write_text('{"wd:Q1": "tt0000001", "wd:Q2": "tt0000002"}', encoding="utf-8")
    assert catalog.get_work("wd:Q2", "real")["imdb_id"] == "tt0000002"
    catalog.save_discovered_works([work("Q1", "tt9999999")])
    assert catalog.get_work("wd:Q1", "real")["imdb_id"] == "tt9999999"
    for override in ({"is_demo": True}, {"source_id": "other"}):
        title = {**work("Q1", "tt9999999"), **override}
        assert "imdb_id" not in catalog._overlay_work(title, {}, {}, {"wd:Q1": "tt0000001"})


def test_bulk_import_preserves_multiple_ids_for_ambiguity_check(monkeypatch):
    def request(url):
        query = parse_qs(urlsplit(url).query)["query"][0]
        assert "wdt:P345" in query and "^tt[0-9]{7,10}$" in query
        return {"results": {"bindings": [
            {"item": {"value": f"http://www.wikidata.org/entity/Q{index}"},
             "en_label": {"value": "Same title"}, "imdb_ids": {"value": values}}
            for index, values in enumerate(["tt0000001", "tt0000002|tt0000003"], 1)
        ]}}

    monkeypatch.setattr(import_catalog, "request", request)
    entities = import_catalog.query_page("us-film", "", 2)
    assert [import_catalog.normalise_entity(entity, "us-film")["imdb_id"]
            for entity in entities] == ["tt0000001", None]
