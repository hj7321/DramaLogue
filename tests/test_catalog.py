"""Catalogue and holding-asset tests use synthetic metadata and no network."""

import base64
from copy import deepcopy
import gzip
import json

import pytest

from backend import catalog
from scripts.import_catalog import normalise_entity


def sample_work(identifier, title, language="en", media="film", country="US", aliases=None):
    return {"id": identifier, "title": title, "original_title": title, "aliases": aliases or [],
            "media_type": media, "countries": [country], "original_language": language,
            "text_languages": [], "source_id": "test-metadata", "source_url": "https://example.org/metadata",
            "status": "metadata_only", "year": None, "is_demo": False,
            "declared_episode_count": None, "verified_episode_count": None, "assets": [], "provenance": {}}


@pytest.fixture
def local_catalog(tmp_path, monkeypatch):
    data = tmp_path / "catalog"
    data.mkdir()
    works = [sample_work("a", "같은 제목", aliases=["Alpha", "最初"]),
             sample_work("b", "같은 제목", aliases=["Beta"]),
             sample_work("c", "일본 작품", "ja", "anime_series", "JP"),
             sample_work("d", "한국 작품", "ko", "other", "KR")]
    (data / "catalog.json").write_text(json.dumps(works), encoding="utf-8")
    (data / "sources.json").write_text("[]", encoding="utf-8")
    (data / "coverage.json").write_text(json.dumps([{"source_id": "test", "scope": "fixture", "status": "partial", "imported_count": 4, "checked_at": None, "note": "test only"}]), encoding="utf-8")
    assets = [{"source_asset_id": "A1", "source_work_id": None, "source_url": "https://example.org/holdings", "metadata": {"제목": "가상의 소장 자료", "기타제목": "Original Alias", "언어": "한국어"}},
              {"source_asset_id": "A2", "source_work_id": None, "source_url": "https://example.org/holdings", "metadata": {"제목": "가상의 소장 자료", "기타제목": "Another edition", "언어": "한국어"}}]
    (data / "kofa-assets.json").write_text(json.dumps(assets), encoding="utf-8")
    monkeypatch.setattr(catalog, "DATA", data)
    monkeypatch.setattr(catalog, "_signature", ())
    return works


def test_same_title_remakes_keep_distinct_ids_and_unknown_fields(local_catalog):
    result = catalog.list_catalog("real", q="같은 제목")
    assert {w["id"] for w in result["items"]} == {"a", "b"}
    assert all(w["year"] is None and w["text_languages"] == [] for w in result["items"])


@pytest.mark.parametrize("query", ["Alpha", "ALPHA", "Ａｌｐｈａ", "最初"])
def test_aliases_unicode_and_case_normalization(local_catalog, query):
    assert [w["id"] for w in catalog.list_catalog("real", q=query)["items"]] == ["a"]


def test_filters_dont_invent_material_language(local_catalog):
    result = catalog.list_catalog("real", language="ja", country="JP", media_type="anime_series")
    assert [w["id"] for w in result["items"]] == ["c"]
    assert catalog.list_catalog("real", language="ja", text_language="ja")["total"] == 0
    assert catalog.list_catalog("real", language="ko", media_type="live_action_series")["total"] == 0


def test_pagination_has_no_duplicates_and_query_changes_reset_cursor(local_catalog):
    first = catalog.list_catalog("real", limit=1)
    second = catalog.list_catalog("real", cursor=first["next_cursor"], limit=1)
    assert first["items"][0]["id"] != second["items"][0]["id"]
    reset = catalog.list_catalog("real", q="Alpha", cursor=first["next_cursor"], limit=1)
    assert reset["items"][0]["id"] == "a"


@pytest.mark.parametrize("cursor", ["a", "!!!", base64.urlsafe_b64encode(b"[]").decode(), base64.urlsafe_b64encode(b'{"query":"x","offset":1e999}').decode()])
def test_malformed_cursor_is_safe(local_catalog, cursor):
    assert catalog.list_catalog("real", cursor=cursor)["total"] == 4
    assert catalog.list_assets(cursor=cursor)["total"] == 2


def test_real_and_demo_never_mix(local_catalog):
    assert catalog.get_work("a", "demo") is None
    assert catalog.get_work("demo-en-1", "real") is None
    assert all(work["is_demo"] for work in catalog.list_catalog("demo", language="en")["items"])


def test_assets_keep_editions_separate_without_inventing_work_identity(local_catalog):
    result = catalog.list_assets(q="가상의 소장 자료", limit=1)
    assert result["total"] == 2
    assert result["items"][0]["source_work_id"] is None
    next_page = catalog.list_assets(q="가상의 소장 자료", cursor=result["next_cursor"], limit=1)
    assert next_page["items"][0]["source_asset_id"] != result["items"][0]["source_asset_id"]
    assert next_page["next_cursor"] is None
    assert "original_language" not in result["items"][0]


def test_hosted_catalog_indexes_compressed_assets_in_temp_storage(local_catalog, tmp_path, monkeypatch):
    source = catalog.DATA / "kofa-assets.json"
    with gzip.open(source.with_suffix(".json.gz"), "wb") as stream:
        stream.write(source.read_bytes())
    source.unlink()
    monkeypatch.setattr(catalog, "HOSTED", True)
    monkeypatch.setattr(catalog.tempfile, "gettempdir", lambda: str(tmp_path))

    assert catalog.list_assets(q="Original Alias")["total"] == 1
    assert (tmp_path / "dramalogue" / "catalog.sqlite3").is_file()
    assert not (catalog.DATA / "catalog.sqlite3").exists()


def test_assets_search_id_alias_and_literal_sql_wildcards(local_catalog):
    assert catalog.list_assets(q="a2")["items"][0]["source_asset_id"] == "A2"
    assert catalog.list_assets(q="original ALIAS")["items"][0]["source_asset_id"] == "A1"
    assert catalog.list_assets(q="%")["total"] == 0
    assert catalog.list_assets(q="_")["total"] == 0
    assert catalog.list_assets(q="' OR 1=1 --")["total"] == 0


def test_missing_metadata_is_not_inferred_from_bucket():
    entity = {"id": "Q123", "labels": {"en": {"value": "A title"}}, "claims": {}}
    work = normalise_entity(entity, "us-series")
    assert work["original_language"] is None
    assert work["countries"] == []
    assert work["year"] is None
    assert work["media_type"] == "other"
    assert work["text_languages"] == []
    missing = deepcopy(entity)
    missing["labels"] = {}
    assert normalise_entity(missing, "us-series") is None
